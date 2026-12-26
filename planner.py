"""原神周记：本地数据、计划导入与提醒时段。"""
import os, re, json, uuid, shutil, tempfile
from pathlib import Path
from datetime import date, datetime, timedelta
from copy import deepcopy

BASE=Path(__file__).resolve().parent
def mon(d): return d-timedelta(days=d.weekday())
def day(s): return date.fromisoformat(s)
def item(d,title,kind="必做",done=False):
    return dict(id=uuid.uuid4().hex,day=d.isoformat(),title=title.strip(),kind=kind,done=done)
def key(t):
    return t["day"],re.sub(r'\s+','',t["title"]).casefold()
def cleanup(s):
    s=re.sub(r'\[([^\]]+)\]\((?:[^()]|\([^()]*\))*\)',r'\1',s)
    return s.replace('**','').replace(chr(96),'').strip()
def parse(s,anchor):
    # Unqualified dates use the week selected in the app. Filename dates can override it.
    week=mon(anchor); current=None; mode="必做"; out=[]; skipped=[]; table=[]
    full=r'(?<!\d)(20\d\d)[-/年]\s*(\d{1,2})[-/月]\s*(\d{1,2})'
    def getdate(v):
        m=re.search(full,v)
        if m:return date(*map(int,m.groups()))
        m=re.search(r'(?<!\d)(\d{1,2})\s*[/月]\s*(\d{1,2})',v)
        if m:
            month,num=map(int,m.groups())
            year=week.year+(1 if week.month==12 and month==1 else -1 if week.month==1 and month==12 else 0)
            return date(year,month,num)
        m=re.search('[周星期]([一二三四五六日天])',v)
        if m:return week+timedelta(days='一二三四五六日天'.index(m[1])%7 if m[1]!='天' else 6)
    def add(d,title,done,mode):
        if not d or not title.strip():skipped.append(title[:45]);return
        if re.match(r'^(?:【弹性】|\[弹性\]|弹性[：:])',title):mode='弹性'
        title=re.sub(r'^(?:【[必弹][做性]】|\[(?:必做|弹性)\]|(?:必做|弹性)[：:])\s*','',title).strip()
        deadline=None
        m=re.search(r'\s*【截止 (\d{4}-\d{2}-\d{2})】$',title)
        if m:
            deadline=day(m[1])
            title=title[:m.start()].strip()
        if title:
            task=item(d,title,mode,done)
            if deadline:
                task['deadline']=str(deadline)
            out.append(task)
    for raw in s.splitlines():
        line=raw.strip().lstrip('\ufeff')
        if line.startswith('#'):
            current=getdate(line);mode="弹性" if "弹性" in line else "必做";continue
        if line.startswith('|'):
            fields=[x.strip() for x in line.strip('|').split('|')]
            if fields[0] in ('日期','时间','星期'):table=fields;continue
            if not table or not re.search(r'\d|周|星期',fields[0]):continue
            d=getdate(fields[0])
            for h,v in zip(table,fields):
                if not re.search('安排|任务|必做|必须完成|弹性|计划',h) or v in ['','—','-','无']:continue
                for part in re.split(r'<br\s*/?>',v,flags=re.I):
                    title=cleanup(part);checked=bool(re.match(r'^(?:- )?\[[xX]\]',title))
                    title=re.sub(r'^(?:- )?\[[ xX]\]\s*','',title)
                    add(d,title,checked,'弹性' if '弹性' in h or any('弹性' in val and '用时' in col for col,val in zip(table,fields)) else '必做')
            continue
        if line.startswith('**弹性'):mode='弹性'
        if line.startswith(('**必做','**必须')):mode='必做'
        m=re.match(r'^[-*+]\s+\[([ xX])\]\s*(.*)',line)
        if m:
            title=cleanup(m[2]);match=re.match(full,title)
            d=current
            if match:d=getdate(title);title=title[match.end():].lstrip('日 ·|')
            add(d,title,m[1].lower()=='x',mode)
    return out,skipped

def merge(existing,new):
    known={key(x) for x in existing};pending=[]
    for t in new:
        if key(t) not in known:
            known.add(key(t));pending.append(t)
    return pending
def export(tasks,all_tasks=None):
    from weekly import transfers, state
    moved=transfers(tasks if all_tasks is None else all_tasks)
    history=[f"- {t['day']} 【{state(t,moved)}】 {t['title']}" for t in tasks if not t['done'] and state(t,moved)]
    tasks=[t for t in tasks if t['done'] or not state(t,moved)]
    lines=[]
    for t in sorted(tasks,key=lambda t:t['day']):
        mark='x' if t['done'] else ' '
        suffix=f" 【截止 {t['deadline']}】" if t.get('deadline') else ''
        lines.append(f"- [{mark}] {t['day']} 【{t['kind']}】 {t['title']}{suffix}")
    if history:
        lines += ['', '## 结转与暂缓记录', *history]
    return '\n'.join(lines)
def due(now,config):
    start=config['start']*60
    minute=now.hour*60+now.minute
    if not config['enabled'] or not start<=minute<config['end']*60:return ''
    at=start+((minute-start)//300)*300
    return now.strftime('%Y-%m-%d')+'-'+str(at//60)
def reminders(tasks,today):
    from weekly import waiting
    return waiting(tasks,today)
class Store:
    def __init__(self,folder):
        self.folder=folder;folder.mkdir(exist_ok=True,parents=True)
        self.file=folder/'周计划.json'
        self.data={'tasks':[],'enabled':True,'start':9,'end':22,'slot':'','snooze':0,
                   'notes':[],'drafts':{},'courses':[],'silence':True}
        if self.file.exists():
            data=json.loads(self.file.read_text(encoding='utf-8-sig'))
            for t in data['tasks']:
                day(t['day'])
                if not t['title'] or not t['id'] or t['kind'] not in ('必做','弹性') or type(t['done'])!=bool:raise ValueError('计划数据格式有误')
            if not 0<=data['start']<data['end']<=24:raise ValueError('时间格式有误')
            self.data.update(data)
        self.saved=deepcopy(self.data)
    def save(self):
        from focus import SCHEMA
        self.data['schema']=max(self.data.get('schema',11),SCHEMA)
        tmp=None
        try:
            with tempfile.NamedTemporaryFile(dir=self.folder,delete=False,mode='w',encoding='utf8') as f:
                tmp=f.name;json.dump(self.data,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
            if self.file.exists():
                backup=self.folder/('备份-'+date.today().isoformat()+'.json')
                if not backup.exists():shutil.copy2(self.file,backup)
                shutil.copy2(self.file,self.folder/'上次保存.json')
            os.replace(tmp,self.file)
            self.saved=deepcopy(self.data)
        except Exception:
            self.data=deepcopy(self.saved);raise
        finally:
            if tmp and Path(tmp).exists():Path(tmp).unlink()
