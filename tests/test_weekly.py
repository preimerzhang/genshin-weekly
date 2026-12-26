"""Run with python -m unittest discover -s tests. Uses disposable local data only."""
import json
import tempfile
import unittest
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from planner import Store, item, day, export, parse, reminders
from weekly import carry, undo_carry, summary, quiet_at, state, transfers


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.week = day('2026-12-28')
        self.next = self.week + timedelta(7)
        self.source = item(self.week,'阅读笔记','弹性')
        self.uid = self.source['id']
        self.request = {self.uid:('结转',self.next)}
        self.tasks = [self.source]
        self.rule = dict(weekday=0,first='2026-12-28',last='2027-01-04',
                         start='09:00',end='11:50',title='课程')

    def test_year_boundary(self):
        new = carry(self.tasks,self.request,self.week)
        self.assertEqual(len(self.tasks),1)
        self.assertEqual(new[0],self.source)
        self.assertFalse(new[1]['done'])
        self.assertEqual(new[1]['kind'],'弹性')
        self.assertEqual(reminders(new,self.week),[])
        self.assertEqual(reminders(new,self.next),[new[1]])
        self.assertIn('2027-01-04',state(new[0],transfers(new)))

    def test_undo_old_transfer_and_reading_links(self):
        child = dict(item(self.next, '新标题', '必做'), origin=self.uid)
        notes = [dict(task=child['id'], day=str(self.next)), dict(task='unrelated')]
        tasks, records = undo_carry(self.tasks+[child], notes, {self.uid:child['id']})
        self.assertEqual(tasks, [dict(self.source, title='新标题', kind='必做')])
        self.assertEqual(records, [dict(task=self.uid, day=str(self.next)), notes[1]])
        self.assertEqual(notes[0]['task'], child['id'])
        self.assertEqual(reminders(tasks,self.week), tasks)
        self.assertEqual(reminders(tasks,self.next), [])
        self.assertNotIn('已转至', export(tasks))
        self.assertNotIn('新标题', summary(dict(tasks=tasks), self.week))
        self.assertEqual(len(carry(tasks,self.request,self.week)), 2)

    def test_undo_preserves_prior_status(self):
        for status in ('暂缓','已取消'):
            self.source['disposition'] = status
            new = carry(self.tasks,self.request,self.week)
            restored,_ = undo_carry(new, [], {self.uid:new[-1]['id']})
            self.assertEqual(restored,self.tasks)

    def test_undo_chain(self):
        two = carry(self.tasks,self.request,self.week)
        mid = two[-1]['id']
        three = carry(two,{mid:('结转', self.next+timedelta(7))}, self.next)
        with self.assertRaisesRegex(ValueError, '最后一次'):
            undo_carry(three, [], {self.uid:mid})
        restored,_ = undo_carry(three, [], {mid:three[-1]['id']})
        self.assertEqual(restored,two)
        self.assertEqual(undo_carry(restored, [], {self.uid:mid})[0], self.tasks)

    def test_undo_batch_is_atomic(self):
        other = item(self.week,'另一项')
        new = carry(self.tasks+[other], {**self.request,other['id']:('结转',self.next)},self.week)
        pairs = {t['origin']:t['id'] for t in new if t.get('origin')}
        new[-1]['done'] = True
        with self.assertRaisesRegex(ValueError,'已完成'):
            undo_carry(new,[],pairs)
        self.assertEqual(len(new),4)
        new[-1]['done'] = False
        self.assertEqual(undo_carry(new,[],pairs)[0], self.tasks+[other])
        with self.assertRaises(ValueError):
            undo_carry(new,[],{self.uid:new[-1]['id']})
        new[-1]['title'] = '阅读 笔记'
        with self.assertRaisesRegex(ValueError,'同名'):
            undo_carry(new,[],pairs)

    def test_no_repeat(self):
        new = carry(self.tasks,self.request,self.week)
        with self.assertRaises(ValueError):
            carry(new,self.request,self.week)
        with self.assertRaises(ValueError):
            carry(self.tasks+[item(self.next,'阅读 笔记')],self.request,self.week)

    def test_do_not_carry_done(self):
        self.source['done']=True
        with self.assertRaises(ValueError):
            carry(self.tasks,self.request,self.week)

    def test_restore_suspended(self):
        for status in ('暂缓','已取消'):
            new = carry(self.tasks,{self.uid:(status,None)},self.week)
            self.assertFalse(reminders(new,self.week))
            back = carry(new,{self.uid:('恢复待办',None)},self.week)
            self.assertEqual(back,self.tasks)

    def test_export_history_not_reimported(self):
        new = carry(self.tasks,self.request,self.week)
        body = export(self.tasks,new)
        self.assertIn('已转至',body)
        self.assertFalse(parse(body,self.week)[0])

    def test_report_separates_progress(self):
        new = carry(self.tasks,self.request,self.week)
        base=dict(day=str(self.week),field='方向 C',title='示例',stage='部分阅读',thought='先核对约束')
        records=[base,dict(base,title='未读论文',stage='待读'),dict(base,title='其他周',day=str(self.next))]
        out = summary(dict(notes=records,tasks=new),self.week)
        self.assertIn('先核对约束',out)
        self.assertIn('部分阅读',out)
        self.assertNotIn('已通读',out)
        self.assertNotIn('未读论文',out)
        self.assertNotIn('其他周',out)
        self.assertNotIn('阅读笔记',out.split('## 3')[0])
        self.assertIn('阅读笔记',out.split('## 3')[1])

    def test_old_data_and_backups(self):
        with tempfile.TemporaryDirectory() as path:
            store = Store(Path(path))
            prior = dict(tasks=self.tasks,theme='yoimiya',start=9,end=22,enabled=True,slot='',snooze=0)
            store.file.write_text(json.dumps(prior),encoding='utf8')
            reloaded = Store(Path(path))
            self.assertEqual(reloaded.data['notes'],[])
            self.assertEqual(reloaded.data['theme'],'yoimiya')
            reloaded.data['courses']=[self.rule]
            reloaded.save()
            self.assertEqual(Store(Path(path)).data,reloaded.data)
            self.assertEqual(json.loads((Path(path)/'上次保存.json').read_text(encoding='utf8')),prior)

    def test_one_time_and_weekly(self):
        cfg = dict(courses=[self.rule])
        for d in ('2026-12-28','2027-01-04'):
            self.assertTrue(quiet_at(datetime.fromisoformat(d+'T09:00'),cfg))
            self.assertFalse(quiet_at(datetime.fromisoformat(d+'T11:50'),cfg))
        for d in ('2026-12-21','2026-12-29','2027-01-11'):
            self.assertFalse(quiet_at(datetime.fromisoformat(d+'T09:10'),cfg))
        self.rule['last']=self.rule['first']
        self.assertFalse(quiet_at(datetime(2027,1,4,10),cfg))

    def test_overlapping_and_disabled(self):
        cfg = dict(courses=[self.rule,dict(self.rule,start='11:30',end='12:30')])
        self.assertEqual(len(quiet_at(datetime(2026,12,28,11,35),cfg)),2)
        self.assertTrue(quiet_at(datetime(2026,12,28,12),cfg))
        cfg['silence']=False
        self.assertFalse(quiet_at(datetime(2026,12,28,12),cfg))

