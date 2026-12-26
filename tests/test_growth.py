import unittest
from datetime import date,timedelta
from planner import item
from growth import credit, affinity, milestones, today_list
from weekly import carry


class GrowthTests(unittest.TestCase):
    def setUp(self):
        self.today=date.today()
        self.t=item(self.today,'读论文')
        self.data={'tasks':[self.t],'sessions':[],'notes':[]}

    def test_toggle(self):
        credit(self.t,True,'furina')
        credit(self.t,True,'yoimiya')
        self.assertEqual(affinity(self.data,'furina')[1],2)
        self.assertEqual(affinity(self.data,'yoimiya')[1],0)
        credit(self.t,False,'furina')
        self.assertEqual(affinity(self.data,'furina')[1],0)
        self.assertNotIn('done_theme',self.t)

    def test_old_tasks_no_reassignment(self):
        self.t['done']=True
        self.assertEqual(affinity(self.data,'ganyu')[1],0)
        self.assertEqual(milestones(self.data)[0][2],1)

    def test_seconds(self):
        self.data['sessions']=[dict(day=str(self.today+timedelta(k)),seconds=150,theme='ganyu') for k in [0,0,1,2]]
        self.assertEqual(affinity(self.data,'ganyu')[1],2)
        self.assertEqual(milestones(self.data)[3][2],3)

    def test_dedupe_books(self):
        self.data['notes']=[dict(title='Alpha',stage=s) for s in ('已通读','已精读','待读')]
        self.assertEqual(milestones(self.data)[4][2],1)

    def test_plans(self):
        self.assertEqual(today_list(self.data,self.today),[self.t])
        self.t['disposition']='暂缓'
        self.assertEqual(today_list(self.data,self.today),[])

    def test_cap(self):
        self.data['sessions']=[dict(day=str(self.today),seconds=10800,theme='ganyu')]*10
        self.assertEqual(affinity(self.data,'ganyu')[0],10)
