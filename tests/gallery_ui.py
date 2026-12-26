import sys, runpy, tempfile, os, traceback
from pathlib import Path
from datetime import date, timedelta
from unittest.mock import patch
from PyQt5.QtWidgets import QApplication, QComboBox, QPushButton, QLabel
from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtGui import QIcon
from PyQt5.QtTest import QTest

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from themes import THEMES, Gallery, art, read_fanart
from planner import Store, item, mon
import duck_sound
m=runpy.run_path(str(root/'main.pyw'))
app=QApplication([])
app.setStyle('Fusion')
app.setWindowIcon(QIcon(str(root/'journal.ico')))
app.setQuitOnLastWindowClosed(False)
assert not app.windowIcon().isNull()
assert len(THEMES) == 13
with tempfile.TemporaryDirectory() as temp, patch('themes.ROOT',Path(temp)):
    art.cache_clear()
    for k in THEMES:
        assert read_fanart(k).isNull()
        assert art(k).size().width()==1116 and art(k).height()==600
    folder=Path(temp)/'fanart'
    folder.mkdir()
    image=folder/'ganyu.png'
    image.write_bytes(b'broken')
    art.cache_clear()
    assert not art('ganyu').isNull()
    assert art('furina').scaledToWidth(372).save(str(image))
    art.cache_clear()
    assert art('ganyu').width()==372
    art.cache_clear()
shots='--preview' in sys.argv
def snap(widget, name):
    if shots:
        assert widget.grab().save(str(root/(name+'.png')))

with tempfile.TemporaryDirectory() as folder, patch.object(duck_sound.winsound,'PlaySound'):
    st=Store(Path(folder))
    st.data['theme']='furina'
    monday=mon(date.today())
    for i,task in enumerate(['整理本周计划，标好优先级','复习数理统计 · 参数估计','读方向 C 的下一篇论文，记录方法与限制','整理组会讨论提纲','补充阅读记录','预留周末复盘时间']):
        st.data['tasks'].append(item(monday+timedelta(i//2),task,'弹性' if i==4 else '必做',i==0))
    st.save()
    original_modal=m['Window'].choose_theme.__globals__['modal']
    def hidden_modal(*args):
        d,b=original_modal(*args)
        d.setAttribute(Qt.WA_DontShowOnScreen)
        return d,b
    m['Window'].choose_theme.__globals__['modal']=hidden_modal
    w=m['Window'](st,True)
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.resize(1050,775)
    w.show()
    app.processEvents()
    assert w.theme_key=='furina' and '原神周记' in w.windowTitle()
    failures=[]
    def exercise(key,commit):
        dlg=app.activeModalWidget()
        try:
            gal=dlg.findChild(Gallery)
            cb=dlg.findChild(QComboBox)
            dlg.resize(1030,706)
            QTest.qWait(70)
            assert gal.columns==5,gal.columns
            cards={c.objectName():c for c in gal.cards}
            if not commit:
                for k in THEMES:
                    assert cards[k].isEnabled() and not art(k).isNull()
                    cards[k].click()
                    assert w.theme_key==k
                    QTest.qWait(15)
                    snap(w,'界面预览' if k=='ganyu' else THEMES[k].name+'-界面预览')
                cards['tsaritsa'].click()
                QTest.qWait(70)
                print('gallery',gal.viewport().size(),gal.verticalScrollBar().maximum())
                snap(dlg,'角色主题预览')
                dlg.resize(496,485)
                QTest.qWait(100)
                assert gal.columns==2 and gal.verticalScrollBar().maximum()>0
                gal.ensureWidgetVisible(cards['navia'],0,4)
                QTest.qWait(40)
                assert gal.verticalScrollBar().value()>0
                snap(dlg,'功能预览/小窗选角')
            cb.setCurrentText(THEMES[key].region)
            QTest.qWait(45)
            assert all(c.isVisible()==(c.theme.region==THEMES[key].region) for c in gal.cards)
            cards[key].click()
            assert w.theme_key==key
            if commit:
                next(b for b in dlg.findChildren(QPushButton) if b.text()=='应用主题').click()
            else:
                dlg.reject()
        except BaseException:
            failures.append(traceback.format_exc())
            dlg.reject()
    for key,commit in [('nahida',False),('tsaritsa',True),('yae',True),('furina',True),('yoimiya',True),('nahida',True)]:
        QTimer.singleShot(50,lambda:exercise(key,commit))
        w.choose_theme()
        assert not failures,failures
        assert w.theme_key==(key if commit else 'furina')
        new=Store(Path(folder)).data
        assert new['theme']==w.theme_key and new['tasks']==st.data['tasks']
    w.resize(1400,900)
    QTest.qWait(100)
    snap(w,'功能预览/宽屏周计划')
    w.resize(640,510)
    w.open_search()
    w.query.setText('论文')
    QTest.qWait(60)
    snap(w,'功能预览/任务搜索')
    with patch.object(m['QDialog'],'show',lambda dlg:None):
        w.notify()
    app.processEvents()
    assert not w.popup.findChild(QLabel,'reminderArt').pixmap().isNull()
    snap(w.popup,'功能预览/纳西妲提醒')
    for key in THEMES:
        w.apply_theme(key)
        assert not w.banner.pix.isNull()
        w.popup.findChild(QLabel,'reminderArt').setPixmap(w.banner.pix.scaledToWidth(373,Qt.SmoothTransformation))
        w.popup.adjustSize()
        snap(w.popup,'功能预览/'+THEMES[key].name+'提醒')
    w.popup.close()
    w.close()
print('13 themes, gallery, filters, persistence, cancel and reminder OK')
