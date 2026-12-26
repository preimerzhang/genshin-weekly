"""Local weekly workflows. Task history, reading and scheduling use separate facts."""
from datetime import timedelta
from copy import deepcopy
from planner import day, mon, key, item

FIELDS = (
    ('problem', '研究问题'), ('method', '核心方法'), ('evidence', '关键证据'),
    ('limits', '局限与未来工作'), ('tts', '与 TTS 的联系'), ('thought', '自己的思考')
)
STAGES = ('待读', '只看了摘要', '部分阅读', '已通读', '已精读')
DECISIONS = ('待判断', '值得精读', '补充查证', '暂不跟进')
WD = '一二三四五六日'


def task_order(t):
    return t['day'], t.get('position', 10**9), t.get('kind') == '弹性'


def entries(items, week):
    return sorted((t for t in items if mon(day(t['day'])) == week),
                  key=task_order)


def transfers(tasks):
    return {t['origin']: t for t in tasks if t.get('origin')}


def state(t, moved):
    if t['done']:
        return '已完成'
    if t['id'] in moved:
        return '已转至 ' + moved[t['id']]['day']
    return t.get('disposition', '')


def carry(tasks, choices, week):
    """Validate the entire batch on a copy. Never silently overwrite a target."""
    result = deepcopy(tasks)
    moved = transfers(result)
    known = {key(t) for t in result}
    sources = {t['id']: t for t in entries(result, week)}
    for uid, (action, target) in choices.items():
        t = sources[uid]
        if t['done'] or uid in moved:
            raise ValueError('这项任务已处理，请重新打开列表。')
        previous = t.pop('disposition', None)
        if action == '结转':
            if target < week + timedelta(days=7):
                raise ValueError('结转日期请选下一周或更晚。同周调整可以直接编辑任务。')
            new = item(target, t['title'], t['kind'])
            if key(new) in known:
                raise ValueError(f"{target} 已有同名任务「{t['title']}」。请调整日期或保留原状。")
            new['origin'] = uid
            if t.get('deadline'):
                new['deadline'] = t['deadline']
            if previous:
                new['origin_state'] = previous
            known.add(key(new))
            result.append(new)
        elif action in ('暂缓', '已取消'):
            t['disposition'] = action
        elif action != '恢复待办':
            raise ValueError('请重新选择处理方式。')
    return result


def undo_carry(tasks, notes, pairs):
    """Undo exact source -> copy links, newest hop first, without mutating live data."""
    result, records = deepcopy(tasks), deepcopy(notes)
    by_id = {t['id']: t for t in result}
    moved = transfers(result)
    if len(by_id) != len(result):
        raise ValueError('任务编号重复，无法安全撤回。')
    for uid, copy_id in pairs.items():
        source, copy = by_id.get(uid), by_id.get(copy_id)
        if (not source or not copy or copy.get('origin') != uid
                or sum(t.get('origin') == uid for t in result) != 1):
            raise ValueError('结转记录已变化或不完整，请重新打开列表。')
        if copy_id in moved:
            raise ValueError(f"这项任务又转到了 {moved[copy_id]['day']}，请从最后一次结转开始撤回。")
        if source['done'] or copy['done']:
            raise ValueError(f"「{copy['title']}」已完成。如需撤回，请先取消完成勾选。")
        # The original ID and date stay in place. Keep edits and reading links.
        source.update(title=copy['title'], kind=copy['kind'])
        if copy.get('deadline'):
            source['deadline'] = copy['deadline']
        else:
            source.pop('deadline', None)
        if copy.get('origin_state'):
            source['disposition'] = copy['origin_state']
        result.remove(copy)
        for r in records:
            if r.get('task') == copy_id:
                r['task'] = uid
    for uid in pairs:
        if sum(key(t) == key(by_id[uid]) for t in result) != 1:
            raise ValueError(f"{by_id[uid]['day']} 已有同名任务，请先修改结转项的标题。")
    return result, records


def reading_text(records):
    out = ['# 科研阅读记录']
    for r in records:
        out += ['', '## ' + r['title'], '', ' · '.join([r['day'],r['field'],r['stage'],r['decision']])]
        for field, label in FIELDS:
            if r.get(field):
                out += ['', '### ' + label, '', r[field]]
    return '\n'.join(out) + '\n'


def summary(data, week):
    """Generate from explicit statuses only. Never infer paper progress from a tick."""
    tasks = data['tasks']
    here = entries(tasks, week)
    notes = entries(data.get('notes', []), week)
    following = entries(tasks, week + timedelta(days=7))
    moved = transfers(tasks)
    done = [t for t in here if t['done']]
    recorded = {r.get('task') for r in notes if r['stage'] != '待读'}
    out = [f"# 周报  {week} — {week + timedelta(days=6)}", '', '## 1 本周做了什么', '']
    activity = []
    for r in notes:
        if r['stage'] == '待读':
            continue
        activity.append(f"- {r['day'][5:]}　{r['field']} · 《{r['title']}》（{r['stage']}）")
        for field, title in FIELDS[:3]:
            if r.get(field):
                activity.append('  - ' + title + '　' + r[field].replace('\n','\n    '))
    activity += ['- 已完成任务　' + t['title'] for t in done if t['id'] not in recorded]
    out += activity or ['（尚无已勾选的任务或实际阅读记录，待补充。）']
    out += ['', '## 2 难点及自己的思考', '']
    thoughts = []
    for r in notes:
        if r['stage'] == '待读' or not any(r.get(k) for k,_ in FIELDS[3:]):
            continue
        thoughts += ['**' + r['title'] + '**', '']
        thoughts += ['- '+title+'　'+r[k].replace('\n','\n  ') for k,title in FIELDS[3:] if r.get(k)]
        thoughts.append('')
    out += thoughts or ['（待补充自己的疑问、理解和判断。）', '']
    out += ['## 3 下周计划', '']
    upcoming = ['- '+t['day'][5:]+' 【'+t['kind']+'】'+t['title'] for t in following if not state(t,moved)]
    out += upcoming or ['（下周尚无待办，请按实际安排补充。）']
    return '\n'.join(out).rstrip()+'\n'


def quiet_at(now, config):
    """Local wall clock. Inclusive start, exclusive end. Any matching interval wins."""
    if not config.get('silence', True):
        return []
    today = now.date().isoformat()
    clock = now.strftime('%H:%M')
    return [r for r in config.get('courses', [])
            if r['first'] <= today <= r['last'] and
            r['weekday'] == now.weekday() and r['start'] <= clock < r['end']]


def waiting(tasks, today):
    moved = transfers(tasks)
    soon = str(today + timedelta(days=1))
    week = str(mon(today))
    current = [t for t in tasks if not state(t, moved) and (
        week <= t['day'] <= str(today) or (t.get('deadline') and t['deadline'] <= soon))]
    return sorted(current, key=lambda t: (t.get('deadline') or '9999-12-31', t['kind'] != '必做', task_order(t)))
