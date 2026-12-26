"""Windows-only native PyQt smoke test. Uses disposable storage and no real sounds."""
import sys
import tempfile
import runpy
from pathlib import Path
from datetime import date, timedelta
from unittest.mock import patch

from PyQt5.QtWidgets import QApplication, QCheckBox, QDialog, QPushButton, QComboBox
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtTest import QTest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import duck_sound
from planner import Store, item, mon
from weekly import carry


def check_recall(w, store, week):
    def click(parent, title):
        next(b for b in parent.findChildren(QPushButton) if b.text()==title).click()

    def respond(title):
        def answer():
            box = QApplication.activeModalWidget()
            assert isinstance(box, QDialog) and box.windowTitle()=='撤回结转'
            assert any(b.isDefault() and b.text()=='取消' for b in box.findChildren(QPushButton))
            click(box, title)
        QTimer.singleShot(20, answer)

    sources = [item(week, '阅读方向 C 论文'), item(week, '复习统计')]
    later = week+timedelta(10)
    changes = {t['id']:('结转',later) for t in sources}
    def prepare():
        store.data['tasks'] = carry(sources,changes,week)
        store.save()
        w.week = week
        w.select(-1)
    prepare()
    respond('取消')
    click(w.scroll,'撤回结转')
    assert Store(store.folder).data['tasks']==store.data['tasks'] and len(store.data['tasks'])==4
    with patch('planner.os.replace',side_effect=OSError('模拟写入失败')), patch('workbench.QMessageBox.warning') as warning:
        respond('确认撤回')
        click(w.scroll,'撤回结转')
        assert warning.called
        assert Store(store.folder).data==store.data and len(store.data['tasks'])==4
    respond('确认撤回')
    click(w.scroll,'撤回结转')
    assert len(Store(store.folder).data['tasks'])==3
    w.jump(1)
    respond('确认撤回')
    click(w.scroll,'撤回结转')
    assert Store(store.folder).data['tasks']==sources
    prepare()
    def batch():
        dlg = QApplication.activeModalWidget()
        choices = [c for c in dlg.findChildren(QComboBox) if c.findText('撤回结转')>=0]
        assert len(choices)==2
        for c in choices:
            c.setCurrentText('撤回结转')
        respond('确认撤回')
        click(dlg,'确认处理')
    QTimer.singleShot(40,batch)
    w.rollover()
    assert Store(store.folder).data['tasks']==sources


def check():
    m = runpy.run_path(str(root/'main.pyw'))
    app = QApplication([])
    app.setStyle('Fusion')
    app.setQuitOnLastWindowClosed(False)
    with tempfile.TemporaryDirectory() as work:
        store = Store(Path(work))
        week = mon(date.today())
        store.data['tasks'] = [item(week+timedelta(k),'任务 '+str(k),'弹性' if k else '必做') for k in range(7)]
        store.save()
        w = m['Window'](store,True)
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.show()
        app.processEvents()
        def hot(key,mod=Qt.NoModifier):
            QApplication.setActiveWindow(w)
            QTest.keyClick(w,key,mod)
            QTest.qWait(45)
        with patch.object(duck_sound.winsound,'PlaySound') as play:
            w.resize(640,510)
            QTest.qWait(50)
            QTest.mouseClick(w.scroll.findChild(QCheckBox),Qt.LeftButton)
            QTest.qWait(460)
            assert play.call_count==1
            assert Store(Path(work)).data['tasks'][0]['done']
            assert not w.banner.spark and abs(w.banner.fraction-1/7)<0.00001
            with patch.object(duck_sound,'quiet_at',return_value=True):
                QTest.mouseClick(w.days[0],Qt.LeftButton)
                QTest.qWait(45)
                assert play.call_count==1
            hot(Qt.Key_F,Qt.ControlModifier)
            assert w.query.isVisible()
            w.query.setText('任务 1')
            assert w.hits.text()=='1 项'
            w.kind.setCurrentIndex(1)
            assert w.hits.text()=='0 项'
            hot(Qt.Key_Escape)
            assert not w.query.isVisible()
            w.resize(1400,900)
            QTest.qWait(55)
            assert w._wide
            hot(Qt.Key_F11)
            assert w.isFullScreen()
            hot(Qt.Key_Escape)
            assert not w.isFullScreen()
            check_recall(w,store,week)
            for k in m['THEMES']:
                w.apply_theme(k)
                assert not w.banner.pix.isNull()
                assert w.grab().width()>=640
            w.close()
            QTimer.singleShot(5,app.quit)
            app.exec_()
    print('Native smoke OK')


if __name__=='__main__':
    check()

