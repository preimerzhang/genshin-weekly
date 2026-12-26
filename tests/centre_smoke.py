"""Native UI checks with temporary plans and no real reminders."""
import sys,runpy,tempfile,traceback
from pathlib import Path
from datetime import date
from unittest.mock import patch
from PyQt5.QtCore import Qt,QTimer
from PyQt5.QtWidgets import QApplication,QTabWidget,QPushButton,QDialog
from PyQt5.QtTest import QTest
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from planner import Store,item
from weekly import quiet_at
import centre
app=QApplication([])
app.setStyle('Fusion')
app.setQuitOnLastWindowClosed(False)
Window=runpy.run_path(str(root/'main.pyw'))['Window']
errors=[]

def button(d,title):
    next(b for b in d.findChildren(QPushButton) if b.text()==title).click()

def shot(d,name):
    QTest.qWait(40)
    if '--preview' in sys.argv:
        folder=root/'__pycache__'
        folder.mkdir(exist_ok=True)
        assert d.grab().save(str(folder/(name+'.png')))

def inspect():
    d=app.activeModalWidget()
    try:
        tabs=d.findChild(QTabWidget)
        button(d,'开始专注')
        assert w.focus.duration==1500
        button(d,'暂停')
        assert w.focus.last is None
        w.focus.elapsed=120
        button(d,'继续')
        button(d,'结束并记录')
        assert len(w.st.data['sessions'])==1
        tabs.setCurrentIndex(1)
        shot(d,'statistics')
        tabs.setCurrentIndex(2)
        assert d.findChild(QTabWidget).currentWidget()
        tabs.setCurrentIndex(0)
        shot(d,'clock')
    except BaseException:
        errors.append(traceback.format_exc())
    finally:
        d.reject()

with tempfile.TemporaryDirectory() as tmp,patch('duck_sound.winsound.PlaySound'):
    st=Store(Path(tmp))
    st.data['tasks']=[item(date.today(),'读论文')]
    st.save()
    w=Window(st,True)
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.show()
    QTest.qWait(60)
    shot(w,'home')
    orig=centre.panel
    def hidden(*args):
        dlg,b=orig(*args)
        dlg.setAttribute(Qt.WA_DontShowOnScreen)
        return dlg,b
    centre.panel=hidden
    QTimer.singleShot(80,inspect)
    w.centre()
    assert not errors,errors
    assert not st.data['tasks'][0]['done']
    w.close()
print('Learning centre OK')
