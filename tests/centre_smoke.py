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
import centre, research
from PyQt5.QtWidgets import QCheckBox,QLineEdit,QListWidget,QComboBox,QPlainTextEdit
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
        board=tabs.currentWidget()
        assert any(x.count()==1 for x in board.findChildren(QListWidget))
        tabs.setCurrentIndex(3)
        book=tabs.currentWidget()
        book.findChild(QComboBox).setCurrentIndex(1)
        def run_nested(fn):
            def handle():
                dlg=app.activeModalWidget()
                try:
                    fn(dlg)
                except BaseException:
                    errors.append(traceback.format_exc())
                    dlg.reject()
            QTimer.singleShot(55,handle)
        def memo(dlg):
            dlg.findChild(QLineEdit).setText('讨论选题')
            dlg.findChild(QPlainTextEdit).setPlainText('再核查一项基线')
            button(dlg,'保存')
        run_nested(memo)
        button(book,'＋ 新建')
        assert len(st.data['memos'])==1
        run_nested(lambda dlg:button(dlg,'确认添加'))
        button(book,'加入计划')
        assert len(Store(Path(tmp)).data['tasks'])==2
        assert st.data['notes'][0]['stage']=='待读'
        shot(d,'meeting')
        tabs.setCurrentIndex(2)
        shot(d,'board')
        def receive(dlg,path,done):
            done([dict(zkey='ABCDEFGH',title='Test paper',doi='',source='',year='')])
        def select_paper(dlg):
            run_nested(lambda dialog:button(dialog,'保存记录'))
            button(dlg,'填写阅读记录')
        with patch.object(research,'zotero',receive),patch('workbench.panel',hidden):
            run_nested(select_paper)
            button(board,'从 Zotero 选择')
        assert st.data['notes'][-1]['zkey']=='ABCDEFGH'
        assert st.data['notes'][-1]['stage']=='待读'
        tabs.setCurrentIndex(4)
        page=tabs.currentWidget()
        toggles={x.text():x for x in page.findChildren(QCheckBox)}
        toggles['显示桌面挂件'].click()
        assert w.desk.isVisible()
        assert '读论文' in w.desk.next.text()
        shot(w.desk,'widget')
        toggles['隐藏任务标题'].click()
        assert '读论文' not in w.desk.next.text() and not w.desk.next.toolTip()
        with patch('growth.quiet_at',return_value=[True]):
            w.sync_widget()
            assert not w.desk.isVisible()
        w.sync_widget()
        toggles['置顶'].click()
        assert w.desk.pin
        w.desk.remember()
        w.desk.close()
        saved=Store(Path(tmp)).data['widget']
        assert saved['enabled'] and saved['private'] and saved['pin']
        assert saved['pos']==[w.desk.x(),w.desk.y()]
        reopened=Window(Store(Path(tmp)),True)
        assert reopened.desk.isVisible() and reopened.desk.pin
        assert not reopened.desk.next.toolTip() and '已隐藏' in reopened.desk.next.text()
        reopened.widget_clock.stop()
        reopened.desk.close()
        reopened.close()
        reopened.deleteLater()
        w.sync_widget()
        assert w.desk.isVisible() and not w.desk.next.toolTip()
        shot(d,'growth')
        toggles['显示桌面挂件'].click()
        assert not w.desk.isVisible()
        tabs.setCurrentIndex(5)

        tabs.setCurrentIndex(0)
        shot(d,'clock')
    except BaseException:
        errors.append(traceback.format_exc())
    finally:
        d.reject()

with tempfile.TemporaryDirectory() as tmp,patch('duck_sound.winsound.PlaySound'):
    st=Store(Path(tmp))
    st.data['tasks']=[item(date.today(),'读论文')]
    st.data['notes']=[dict(id='1',day=str(date.today()),title='服务组合中的局部重规划',stage='待读',decision='待判断',field='方向 C')]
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
    research.panel=hidden
    QTimer.singleShot(80,inspect)
    w.centre()
    assert not errors,errors
    assert not st.data['tasks'][0]['done']
    w.mark(st.data['tasks'][0],True)
    assert Store(Path(tmp)).data['tasks'][0]['done_theme']==w.theme_key
    w.mark(st.data['tasks'][0],False)
    assert 'done_theme' not in Store(Path(tmp)).data['tasks'][0]
    w.close()
print('Learning centre OK')
