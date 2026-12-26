"""Exercise v1.1 using isolated sample data, with no startup or sound changes."""
import sys, tempfile, runpy, traceback
from pathlib import Path
from datetime import date, timedelta
from unittest.mock import patch
from PyQt5.QtWidgets import QLabel as mLabel, QApplication, QPushButton, QCheckBox, QPlainTextEdit, QComboBox, QDateEdit
from PyQt5.QtCore import Qt, QTimer, QDate, QPoint, QPointF, QMimeData
from PyQt5.QtGui import QDropEvent, QDragEnterEvent, QDragMoveEvent
from PyQt5.QtTest import QTest

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from planner import Store, mon, item
import schedule_ui
from schedule_ui import MonthView, TaskRow, Grip, MIME
from weekly import entries
import duck_sound

app=QApplication([])
app.setStyle('Fusion')
app.setQuitOnLastWindowClosed(False)
Window=runpy.run_path(str(root/'main.pyw'))['Window']
today=date.today()
week=mon(today)
def screenshot(w, name):
    if '--preview' in sys.argv:
        w.grab().save(str(root/('__pycache__/'+name+'.png')))


with tempfile.TemporaryDirectory() as tmp, patch.object(duck_sound.winsound,'PlaySound'):
    store=Store(Path(tmp))
    store.data['courses']=[dict(first=str(week),last=str(week),weekday=0,start='14:00',end='16:30',title='学术交流')]
    a=dict(item(week,'完成课程报告'),deadline=str(today-timedelta(1)))
    b=item(week,'整理学习计划','弹性')
    c=dict(item(week+timedelta(1),'阅读一篇论文，记录研究问题和关键证据'),deadline=str(today+timedelta(1)))
    store.data['tasks']=[a,b,c]
    w=Window(store,True)
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.show()
    QTest.qWait(60)
    errors=[]
    def edit():
        dlg=app.activeModalWidget()
        try:
            dlg.findChild(QPlainTextEdit).setPlainText('整理周报')
            dlg.findChildren(QDateEdit)[0].setDate(QDate(week))
            dlg.findChildren(QCheckBox)[0].setChecked(True)
            dlg.findChildren(QComboBox)[1].setCurrentText('每周')
            dlg.findChildren(QDateEdit)[2].setDate(QDate(week+timedelta(21)))
            screenshot(dlg,'edit')
            next(x for x in dlg.findChildren(QPushButton) if x.text()=='保存').click()
        except BaseException:
            errors.append(traceback.format_exc())
            dlg.reject()
    old_panel=schedule_ui.panel
    def panel(*args):
        dlg,box=old_panel(*args)
        dlg.setAttribute(Qt.WA_DontShowOnScreen)
        return dlg,box
    schedule_ui.panel=panel
    class HiddenMonth(MonthView):
        def __init__(self, host):
            super().__init__(host)
            self.setAttribute(Qt.WA_DontShowOnScreen)
    schedule_ui.MonthView=HiddenMonth
    QTimer.singleShot(60,edit)
    w.edit()
    assert not errors,errors
    saved=Store(Path(tmp)).data['tasks']
    assert len(saved)==7
    assert not any(t.get('done_theme') for t in saved[3:])
    w.mark(store.data['tasks'][3], True)
    assert Store(Path(tmp)).data['tasks'][3]['done_theme']==w.theme_key
    w.mark(store.data['tasks'][3], False)
    assert 'done_theme' not in Store(Path(tmp)).data['tasks'][3]
    QTest.qWait(50)
    screenshot(w,'week')
    w.resize(640,510)
    QTest.qWait(80)
    screenshot(w,'narrow')
    assert w.width()==640,w.width()
    def drop(uid,target,lower):
        source=next(g for g in w.scroll.findChildren(Grip) if g.uid==uid)
        class Drop(QDropEvent):
            def source(self):
                return source
        mime=QMimeData()
        mime.setData(MIME,uid.encode())
        e=Drop(QPointF(6,target.height()-1 if lower else 1),Qt.MoveAction,mime,Qt.LeftButton,Qt.NoModifier)
        class Enter(QDragEnterEvent):
            def source(self):
                return source
        enter=Enter(QPoint(6,2),Qt.MoveAction,mime,Qt.LeftButton,Qt.NoModifier)
        QApplication.sendEvent(target,enter)
        assert enter.isAccepted(), 'drag enter was not dispatched'
        move=QDragMoveEvent(QPoint(6,2),Qt.MoveAction,mime,Qt.LeftButton,Qt.NoModifier)
        QApplication.sendEvent(target,move)
        assert move.isAccepted(), 'drag move was not dispatched'
        QApplication.sendEvent(target,e)
        assert e.isAccepted()
        QTest.qWait(40)
    drop(b['id'],next(x for x in w.scroll.findChildren(TaskRow) if x.anchor==a['id']),False)
    assert entries(store.data['tasks'],week)[0]['id']==b['id']
    drop(b['id'],w.days[4],True)
    assert Store(Path(tmp)).data['tasks'][1]['day']==str(week+timedelta(3))
    def check_month():
        dlg=app.activeModalWidget()
        try:
            assert isinstance(dlg,MonthView)
            dlg.month=week.replace(day=1)
            dlg.choose(week)
            assert any('学术交流' in dlg.agenda.item(i).text() for i in range(dlg.agenda.count()))
            assert len(dlg.tiles)==42
            screenshot(dlg,'month')
            dlg.shift(1)
            dlg.shift(-1)
            next(tile for tile in dlg.tiles if tile.when==week+timedelta(3)).click()
            dlg.open_day()
        except BaseException:
            errors.append(traceback.format_exc())
            dlg.reject()
    QTimer.singleShot(60,check_month)
    w.month_btn.click()
    assert not errors,errors
    assert w.pick==3
    w.notify(True)
    assert w.popup and w.popup.isVisible()
    assert any('逾期' in label.text() for label in w.popup.findChildren(mLabel))
    w.popup.close()
    w.close()
    print('v1.1 task creation, repeat, calendar, drop handling and persistence OK')
