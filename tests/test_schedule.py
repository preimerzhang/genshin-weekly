"""v1.1 date, carry, order and reminder regression tests."""
import unittest
from tempfile import TemporaryDirectory
from datetime import date, timedelta
from pathlib import Path
from planner import Store, item, export, parse
from schedule import occurrences, revise, removable_future, reposition, deadline_info
from weekly import entries, waiting, carry, undo_carry

M = date(2026,12,28)


class ScheduleTests(unittest.TestCase):
    def test_month_day(self):
        last = date(2027,1,31)
        self.assertEqual(occurrences(last,'每月',date(2027,4,30)),[last,date(2027,3,31)])
        self.assertEqual(len(occurrences(M,'工作日',M+timedelta(6))),5)
        self.assertEqual(len(occurrences(M,'每两周',M+timedelta(14))),2)
        self.assertRaises(ValueError,occurrences,M,'每天',M+timedelta(367))

    def test_repeat(self):
        v = dict(item(M,'周报',done=True),deadline='2026-12-30')
        batch = revise([],None,v,'每周',M+timedelta(21))
        self.assertEqual(len({t['id'] for t in batch}),4)
        self.assertEqual(batch[1]['deadline'],'2027-01-06')
        self.assertFalse(batch[1]['done'])
        batch[2]['done'] = True
        data = dict(tasks=batch,notes=[dict(task=batch[3]['id'])])
        self.assertEqual(removable_future(data,batch[0],M),{batch[1]['id']})
        edit = item(M,'新标题')
        out = revise(batch,batch[0],edit,'不重复',M)
        self.assertNotIn('deadline',out[0])
        self.assertEqual(out[0]['id'],batch[0]['id'])
        self.assertEqual(out[1:],batch[1:])

    def test_no_partial(self):
        tasks = [item(M+timedelta(2),'作业')]
        self.assertRaises(ValueError,revise,tasks,None,item(M,'作业'),'每天',M+timedelta(7))
        self.assertEqual(len(tasks),1)

    def test_deadline_and_carry(self):
        t = dict(item(M,'周报'),deadline=str(M))
        tasks = carry([t],{t['id']:('结转',M+timedelta(7))},M)
        self.assertEqual(waiting(tasks,M),tasks[1:])
        self.assertEqual(deadline_info(tasks[1],M+timedelta(8))[0],'逾期 8 天')
        tasks[1]['deadline']='2027-01-05'
        result,_=undo_carry(tasks,[],{t['id']:tasks[1]['id']})
        self.assertEqual(result[0]['deadline'],'2027-01-05')

    def test_reminders(self):
        urgent = dict(item(M,'A'),deadline=str(M))
        soon = dict(item(M+timedelta(8),'B'),deadline=str(M+timedelta(8)))
        old = item(M,'无需提醒')
        self.assertEqual(waiting([soon,old,urgent],M+timedelta(7)),[urgent,soon])
        urgent['done']=True
        soon['disposition']='暂缓'
        self.assertFalse(waiting([urgent,soon],M+timedelta(7)))

    def test_drag_persists(self):
        a,b,c = item(M,'A'),item(M,'B','弹性'),item(M+timedelta(1),'C')
        c['deadline']=str(M+timedelta(2))
        out = reposition([a,b,c],b['id'],M,a['id'])
        self.assertEqual([t['title'] for t in entries(out,M)],['B','A','C'])
        out = reposition(out,c['id'],M,b['id'],True)
        with TemporaryDirectory() as tmp:
            st=Store(Path(tmp))
            st.data['tasks']=out
            st.save()
            ordered = entries(Store(Path(tmp)).data['tasks'], M)
            self.assertEqual([x['title'] for x in ordered],['B','C','A'])
            self.assertEqual(ordered[1]['deadline'],c['deadline'])
            self.assertEqual(ordered[1]['id'],c['id'])
            copy,_ = parse(export(ordered),M)
            self.assertEqual(copy[1]['deadline'],c['deadline'])

    def test_move_conflict(self):
        t=item(M,'测验')
        other=item(M+timedelta(1),'测验')
        self.assertRaises(ValueError,reposition,[t,other],t['id'],M+timedelta(1))
        self.assertRaises(ValueError,reposition,[t],t['id'],M+timedelta(7))
        self.assertEqual(t['day'],str(M))
