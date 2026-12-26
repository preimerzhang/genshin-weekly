from unittest import TestCase
from tempfile import TemporaryDirectory
from datetime import date
from pathlib import Path
from planner import Store, item, mon
from focus import Focus, stats, snapshot, restore, read_backup, validate

class FocusTest(TestCase):
    def test_pause_sleep_rest(self):
        c=Focus()
        c.start(0,1)
        c.tick(5)
        c.tick(99)
        self.assertIsNone(c.last)
        self.assertEqual(c.elapsed,5)
        c.last=108
        for i in range(109,164):
            ended=c.tick(i)
        self.assertTrue(ended)
        self.assertEqual(c.record(date.today(),'ganyu')['seconds'],60)
        c.rest=True
        self.assertIsNone(c.record(date.today(),'ganyu'))

    def test_backup(self):
        with TemporaryDirectory() as tmp:
            st=Store(Path(tmp))
            old=Path(tmp)/'old.json'
            snapshot(st,old)
            self.assertRaises(FileExistsError,snapshot,st,old)
            st.data['tasks']=[item(date.today(),'A')]
            st.save()
            before=restore(st,read_backup(old))
            self.assertEqual(read_backup(before)['tasks'][0]['title'],'A')
            self.assertEqual(Store(Path(tmp)).data['tasks'],[])

    def test_reject(self):
        with TemporaryDirectory() as tmp:
            s=Store(Path(tmp))
            s.save()
            raw=s.file.read_bytes()
            for bad in ({},dict(s.data,schema=99),dict(s.data,tasks=[{}]),dict(s.data,sessions=[{'seconds':-1}])):
                self.assertRaises(ValueError,restore,s,bad)
                self.assertEqual(raw,s.file.read_bytes())

    def test_count(self):
        d=date.today()
        t=item(d,'A')
        f=Focus()
        f.start(1,25,t)
        f.tick(7)
        result=stats(dict(tasks=[t],notes=[dict(day=str(d),stage='待读')],sessions=[f.record(d,'yae')]),mon(d))
        self.assertEqual((result['total'],result['done'],result['readings']),(6,0,0))
