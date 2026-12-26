from unittest import TestCase
from unittest.mock import patch
from datetime import date
from research import lane, linked, unpack, query, request_local, transfer_action, zkey, launch
from focus import validate
from planner import Store
import tempfile
from pathlib import Path

class ResearchTests(TestCase):
    def test_status(self):
        for decision,stage,expected in [('待判断','待读','待读'),('补充查证','已通读','待核对'),
                ('值得精读','已通读','待精读'),('暂不跟进','部分阅读','暂不跟进'),
                ('待判断','已精读','已精读')]:
            self.assertEqual(lane(dict(decision=decision,stage=stage)),expected)

    def test_link(self):
        old={'title':'old','doi':'TEST'}
        incoming={'title':'new','doi':'test','zkey':'ABCDEFGH'}
        self.assertIs(linked([old],incoming),old)
        self.assertIsNone(linked([],incoming))

    def test_attachment(self):
        rows=[{'key':'ABCDEFGH','data':{'itemType':'attachment','contentType':'application/pdf'}},
              {'key':'ABCDEFGI','data':{'itemType':'note'}}]
        self.assertEqual(len(unpack(rows, True)),1)
        self.assertEqual(unpack(rows,False),[])
        self.assertIn('A%26B',query('A&B'))
        self.assertRaises(ValueError,query,parent='../other')
        with patch('research.QDesktopServices.openUrl',return_value=True) as opener:
            launch(None,'ABCDEFGH',True)
            self.assertEqual(opener.call_args.args[0].toString(),'zotero://open-pdf/library/items/ABCDEFGH')

    def test_offline(self):
        with patch('research.HTTPConnection.request',side_effect=ConnectionRefusedError):
            self.assertIsNone(request_local(query('test')))

    def test_actions(self):
        data=dict(tasks=[])
        m={'id':'x'}
        t=transfer_action(data,m,date.today(),'one')
        self.assertFalse(t['done'])
        self.assertEqual(t['memo_id'],'x')
        self.assertRaises(ValueError,transfer_action,data,m,date.today(),'one')
        self.assertEqual(len(data['tasks']),1)

    def test_bad_memos(self):
        with tempfile.TemporaryDirectory() as d:
            data=Store(Path(d)).data
            self.assertRaises(ValueError,validate,dict(data,memos=['not a memo']))
