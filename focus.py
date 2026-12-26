"""Local focus records and validated snapshot restore."""
import json
from datetime import datetime, timedelta
from copy import deepcopy
from pathlib import Path
from uuid import uuid4
from planner import day, mon
from weekly import entries, state, transfers

SCHEMA = 14


def stats(data, week):
    sessions = entries(data.get('sessions', []), week)
    times = [0] * 7
    for s in sessions:
        times[day(s['day']).weekday()] += s['seconds']
    moved = transfers(data['tasks'])
    tasks = [t for t in entries(data['tasks'], week) if t['done'] or not state(t, moved)]
    return dict(days=times, total=sum(times), sessions=sessions,
                done=sum(t['done'] for t in tasks), count=len(tasks),
                readings=sum(t['stage'] != '待读' for t in entries(data['notes'], week)))


def valid(cond):
    if not cond:
        raise ValueError('备份不完整、格式有误或版本过新，未更改数据。')


def validate(data):
    valid(isinstance(data, dict) and type(data.get('schema', 11)) is int and data.get('schema',11) <= SCHEMA)
    valid(type(data.get('start')) is int and type(data.get('end')) is int and
          0 <= data['start'] < data['end'] <= 24 and type(data.get('enabled')) is bool)
    for section, keys in {'tasks':'id day title kind', 'notes':'id day title field stage decision',
                          'courses':'id title first last start end', 'sessions':'id day title'}.items():
        rows = data.get(section, [] if section=='sessions' else None)
        valid(isinstance(rows, list))
        seen = set()
        for row in rows:
            valid(isinstance(row,dict) and all(isinstance(row.get(k),str) and row[k] for k in keys.split()))
            valid(row['id'] not in seen)
            seen.add(row['id'])
            for k in ('day','first','last','deadline'):
                if k in row:
                    valid(isinstance(row[k],str) and str(day(row[k]))==row[k])
            if section=='tasks':
                valid(row['kind'] in ('必做','弹性') and type(row.get('done')) is bool and
                      type(row.get('position',0)) is int and isinstance(row.get('origin',''), str))
            if section=='courses':
                valid(row.get('weekday') in range(7) and row['first']<=row['last'] and row['start']<row['end'])
                for k in ('start','end'):
                    datetime.strptime(row[k],'%H:%M')
            if section=='sessions':
                valid(type(row.get('seconds')) is int and 0 < row['seconds'] <= 10800)
    valid(isinstance(data.get('drafts'),dict) and all(isinstance(d,dict) and
          all(isinstance(d.get(k),str) for k in ('body','source')) for d in data['drafts'].values()))
    valid(isinstance(data.get('snooze',0),(int,float)) and type(data.get('click_volume',35)) is int)
    valid(isinstance(data.get('theme',''),str))
    for t in data['tasks']:
        for k in ('cycle','disposition','series','origin_state'):
            valid(isinstance(t.get(k,''),str))
    for r in data['notes']:
        valid(all(isinstance(r.get(k,''),str) for k in
                  ('problem','method','evidence','limits','tts','thought')))
        valid(r.get('task') is None or isinstance(r['task'],str))
    valid(isinstance(data.get('memos',[]),list))
    for memo in data.get('memos',[]):
        valid(isinstance(memo,dict) and all(isinstance(memo.get(k),str) for k in
              ('title','day','id','body','kind')) and isinstance(memo.get('paper',''),str))
        day(memo['day'])
    import re
    for note in data['notes']:
        if 'zkey' in note:
            valid(isinstance(note['zkey'],str) and re.fullmatch('[A-Z0-9]{8}',note['zkey']))
        valid(isinstance(note.get('doi',''),str))
    cfg=data.get('widget',{})
    valid(isinstance(cfg,dict) and all(type(cfg.get(k,False)) is bool for k in ('enabled','pin','private')))
    if 'pos' in cfg:
        valid(isinstance(cfg['pos'],list) and len(cfg['pos'])==2 and
              all(type(x) is int and abs(x)<1000000 for x in cfg['pos']))
    return data


def snapshot(store, path):
    # Never overwrite an existing file, including the active database.
    body=json.dumps(validate(store.data), ensure_ascii=False, indent=2, allow_nan=False)
    with Path(path).open('x',encoding='utf8') as f:
        f.write(body)


def read_backup(path):
    return validate(json.loads(Path(path).read_text(encoding='utf-8-sig')))


def restore(store, candidate):
    value=deepcopy(validate(candidate))
    before=store.folder/('恢复前-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.json')
    snapshot(store,before)
    value.update(slot='',snooze=0)
    store.data=value
    store.save()
    return before


class Focus:
    """Count active ticks; pause on large gaps such as system sleep."""
    def __init__(self):
        self.last=None
        self.task=None
        self.elapsed=0
        self.duration=0
        self.rest=False
        self.hint='选择任务，留一段不被打扰的时间。'

    def start(self, now, minutes, task=None, rest=False):
        if self.duration:
            return
        self.duration=minutes*60
        self.rest=rest
        self.last=now
        self.task=task
        self.hint='休息中' if rest else (task['title'] if task else '自由专注')

    def tick(self,now):
        if self.last is None:
            return False
        delta=now-self.last
        if delta>10 or delta<0:
            self.last=None
            return False
        self.elapsed=min(self.duration,self.elapsed+delta)
        self.last=now
        return self.elapsed>=self.duration

    def record(self,today,theme):
        if self.rest or self.elapsed < 1:
            return None
        return dict(id=uuid4().hex, day=str(today), task=self.task and self.task['id'],
                    title=self.hint, seconds=int(self.elapsed), theme=theme,
                    complete=self.elapsed>=self.duration)
