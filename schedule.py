"""Date-based scheduling. A recurrence is a bounded batch of independent tasks."""
from datetime import timedelta
from uuid import uuid4

from planner import day, item, key, mon
from weekly import state, transfers, task_order

REPEATS = ('不重复', '每天', '工作日', '每周', '每两周', '每月')


def occurrences(start, rule, until):
    if rule == '不重复':
        return [start]
    if rule not in REPEATS or not 0 <= (until-start).days <= 366:
        raise ValueError('重复结束日期须在计划日到之后 366 天以内。')
    if rule == '工作日' and start.weekday() >= 5:
        raise ValueError('工作日重复请从周一到周五开始。')
    dates = []
    for offset in range((until-start).days+1):
        d = start + timedelta(days=offset)
        if (rule == '每天' or (rule == '工作日' and d.weekday() < 5)
                or (rule == '每周' and offset % 7 == 0)
                or (rule == '每两周' and offset % 14 == 0)
                or (rule == '每月' and d.day == start.day)):
            dates.append(d)
    return dates


def revise(tasks, original, value, rule, until):
    """Validate the whole batch before replacing the in-memory list."""
    start = day(value['day'])
    deadline = value.get('deadline')
    series = (original or {}).get('series')
    if rule != '不重复' and original and (series or original.get('origin')):
        raise ValueError('已有重复任务和结转任务仅支持单次编辑。')
    dates = occurrences(start, rule, until)
    if len(dates) == 1 and rule != '不重复':
        raise ValueError('结束日期内只有一次任务，请延长重复范围。')
    if original and original.get('origin'):
        src = next((x for x in tasks if x['id'] == original['origin']), None)
        if src and mon(start) <= mon(day(src['day'])):
            raise ValueError('结转任务需安排在原任务所在周之后。')
    known = {key(x) for x in tasks if x is not original}
    batch = []
    sid = uuid4().hex if len(dates) > 1 else None
    for i, d in enumerate(dates):
        t = item(d, value['title'], value['kind'], value['done'] if i == 0 else False)
        if key(t) in known:
            raise ValueError(f'{d} 已有同名任务，本次没有保存。')
        if not i and original:
            t['id'] = original['id']
            t = {**original, **t}
            if t['day'] != original['day']:
                t.pop('position', None)
        if sid:
            t.update(series=sid, cycle=rule)
        if deadline:
            try:
                t['deadline'] = str(day(deadline) + (d-start))
            except OverflowError:
                raise ValueError('截止日期超出可用范围。')
        else:
            t.pop('deadline', None)
        batch.append(t)
    result = list(tasks)
    if original:
        result[result.index(original)] = batch.pop(0)
    return result + batch


def removable_future(data, t, today):
    """Exclude linked instances, past work and exceptions already handled."""
    if not t.get('series'):
        return set()
    moved = transfers(data['tasks'])
    linked = {n.get('task') for n in data['notes']}
    return {x['id'] for x in data['tasks'] if x.get('series') == t['series']
            and x['day'] > t['day'] and x['day'] >= str(today)
            and not state(x, moved) and x['id'] not in linked and not x.get('origin')}


def reposition(tasks, uid, target, anchor=None, after=False):
    """Return a new list. Keep deadlines, task IDs and all reading links intact."""
    idx = {t['id']: t for t in tasks}
    src = idx.get(uid)
    if not src or state(src, transfers(tasks)):
        raise ValueError('仅待办任务可以拖动。')
    if mon(target) != mon(day(src['day'])):
        raise ValueError('跨周请使用编辑或任务结转。')
    if anchor == uid:
        return tasks
    new = dict(src, day=str(target))
    if any(t is not src and key(t) == key(new) for t in tasks):
        raise ValueError('目标日期已有同名任务。')
    row = sorted((t for t in tasks if t['day'] == str(target) and t is not src), key=task_order)
    at = len(row)
    if anchor:
        if idx.get(anchor) not in row:
            raise ValueError('目标已变更，请重新拖动。')
        at = row.index(idx[anchor]) + int(after)
    row.insert(at, new)
    edited = {t['id']: dict(t, position=i) for i, t in enumerate(row)}
    return [edited.get(t['id'], t) for t in tasks]


def deadline_info(t, today):
    if not t.get('deadline') or t['done']:
        return '', ''
    until = day(t['deadline'])
    n = (until-today).days
    if n < 0:
        return f'逾期 {-n} 天', '#b33b47'
    if n <= 1:
        return ('今天截止' if n == 0 else '明天截止'), '#ae5606'
    return f'{until.month}/{until.day} 截止 · 剩 {n} 天', ''
