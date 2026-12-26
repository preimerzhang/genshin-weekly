import sys, os, time, re, winreg, traceback
from planner import *
from centre import Centre
from growth import Desk, credit
from workbench import Workspace
from studio import DUCK, Tick, rail, svg_image
from duck_sound import DuckSound
from weekly import quiet_at
from weekly import state, transfers, task_order
from schedule import deadline_info
from schedule_ui import DayButton, Grip, MonthView, TaskRow, edit_task
from themes import THEMES, Gallery, art, paint_art
from string import Template
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from PyQt5.QtWidgets import *
from PyQt5.QtNetwork import QLocalServer,QLocalSocket

APP='原神周记'
EXE=BASE/'原神周记.exe'
RUN=r'Software\Microsoft\Windows\CurrentVersion\Run'
REG='GanyuWeekLocal'
WD='一二三四五六日'
def boot(value=None):
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,RUN,0,winreg.KEY_QUERY_VALUE|(winreg.KEY_SET_VALUE if value is not None else 0)) as k:
        cmd='"'+str(EXE)+'" --quiet'
        if value:
            if not EXE.exists():raise FileNotFoundError(EXE)
            winreg.SetValueEx(k,REG,0,winreg.REG_SZ,cmd)
        elif value is False:
            try:winreg.DeleteValue(k,REG)
            except FileNotFoundError:pass
        try:return winreg.QueryValueEx(k,REG)[0]==cmd
        except FileNotFoundError:return False
STYLE=Template("""
QWidget { selection-background-color:$accent;selection-color:white;color:$ink;font-family:"Microsoft YaHei UI";font-size:14px; }
QMainWindow,QDialog,QWidget#base {background:$base}
QLabel {background:transparent;}
QLabel#logo {color:$ink;font-weight:bold;font-size:19px}
QLabel#hint {color:$muted;font-size:13px}
QLabel#big {color:$ink;font-weight:bold;font-size:23px;}
QLabel#required,QLabel#extra {border-radius:7px;background:$soft;color:$strong;padding:3px 9px;font-size:12px;}
QLabel#extra {background:$secondary_bg;color:$secondary}
QPushButton { background:white;border:1px solid $line;border-radius:9px;padding:8px 15px;font-weight:500;}
QPushButton:hover{background:$soft;border-color:$glint}
QPushButton#main,QPushButton:checked{background:$accent;border-color:$accent;color:white}
QPushButton#main:hover,QPushButton:checked:hover {background:$strong}
QPushButton:disabled {color:$muted;background:$base;}
QPushButton#small {padding:5px 10px;font-size:13px;color:$strong;}
QPushButton#danger {color:#a14040}
QPushButton#day {padding:7px 4px;font-size:14px;}
QLineEdit,QDateEdit,QComboBox,QSpinBox,QPlainTextEdit,QListWidget{padding:8px;background:white;border:1px solid $track;border-radius:8px;}
QLineEdit:focus,QPlainTextEdit:focus { border-color:$accent }
QScrollArea,QWidget#items {background:transparent;border:none}
QFrame#row {background:white;border-radius:12px;border:1px solid $line}
QScrollBar:vertical {width:8px;background:transparent;margin:0}
QScrollBar::handle:vertical {background:$track;min-height:28px;border-radius:4px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0}
QCheckBox {spacing:10px}
QCheckBox::indicator {width:19px;height:19px}
QListWidget::item {padding:7px;border-bottom:1px solid $soft;color:$ink}
QListWidget::item:selected {background:$soft;color:$strong;border-radius:6px;}
QListWidget::item:hover {background:$soft;color:$strong;}
QTimeEdit {padding:8px;background:white;border:1px solid $track;border-radius:8px;}
QFrame#rail {background:white;border:none;border-right:1px solid $line;}
QPushButton#railButton {border:0;background:transparent;padding:0}
QLabel#railTitle {font-size:12px;font-weight:600;color:$muted;padding:9px 0 2px 13px}
QLabel#dayTitle {color:$ink;font-size:14px;font-weight:600}
QLabel#dayCount {font-size:12px;color:$muted}
QLabel#taskDone {color:$muted;text-decoration:line-through;font-size:15px;}
QLabel#taskName {color:$ink;font-size:15px;}
QLabel#taskPast {color:$muted;font-size:14px;}
QPushButton#link {background:transparent;color:$strong;border:none;padding:5px 8px;font-size:13px;}
QPushButton#link:hover {background:$soft;}
QPushButton#day {padding:8px 0;font-size:13px;border-radius:10px;}
QPushButton#day[today="true"]:!checked {color:$strong;border:1px solid $accent;}
QPushButton#small:hover {background:$soft;}
QFrame#taskGroup {background:white;border:1px solid $line;border-radius:13px;}
QFrame#divider {background:$line;border:none;}
QFrame#taskRow {background:transparent;border-radius:9px}
QFrame#taskRow:hover {background:$base}
QPushButton:pressed {padding-top:9px;padding-bottom:7px}
QSlider::groove:horizontal {height:6px;border-radius:3px;background:$track;}
QSlider::sub-page:horizontal {background:$accent;border-radius:3px;}
QSlider::handle:horizontal {background:$accent;width:16px;margin:-5px 0;border-radius:8px;}
QLabel#soundValue {color:$strong;font-weight:bold;font-size:15px;}
""")
CSS=STYLE.substitute(vars(THEMES['ganyu']))
def label(text,style='',wrap=False):
    l=QLabel(str(text));l.setTextFormat(Qt.PlainText);l.setObjectName(style);l.setWordWrap(wrap);return l
def button(title,fn=None,style=''):
    b=QPushButton(title);b.setObjectName(style);b.setCursor(Qt.PointingHandCursor);b.setAutoDefault(False)
    if fn:b.clicked.connect(lambda checked=False:fn())
    return b
def row(box):
    h=QHBoxLayout();h.setSpacing(9);box.addLayout(h);return h
def box(w,margin=20,space=12):
    b=QVBoxLayout(w);b.setContentsMargins(margin,margin,margin,margin);b.setSpacing(space);return b
def modal(w,title,width=490):
    d=QDialog(w);d.setWindowTitle(title);d.setMinimumWidth(width);b=box(d,23,14);b.addWidget(label(title,'big'));return d,b
def lineDate(d):return f'{d.month} 月 {d.day} 日  周{WD[d.weekday()]}'
def span(d):return f'{d.year} 年 {d.month} 月 {d.day} 日  —  '+(f'{(d+timedelta(6)).year} 年 ' if (d+timedelta(6)).year!=d.year else '')+f'{(d+timedelta(6)).month} 月 {(d+timedelta(6)).day} 日'
class Banner(QWidget):
    def __init__(self):
        super().__init__();self.setFixedHeight(193);self.set_theme('ganyu')
        self.info=('','',0,0)
        self.split=''
        self.fraction=0.0
        self.motion=QVariantAnimation(self)
        self.motion.setDuration(370)
        self.motion.setEasingCurve(QEasingCurve.OutCubic)
        self.motion.valueChanged.connect(self.advance)
        self.spark=False
        self.motion.finished.connect(self.end_motion)
    def advance(self,value):
        self.fraction=float(value)
        self.update()
    def end_motion(self):
        self.spark=False
        self.update()
    def progress(self,info,animate):
        self.motion.stop()
        self.info=info
        fraction=info[2]/info[3] if info[3] else 0.
        self.spark=animate and fraction>self.fraction
        if animate and fraction!=self.fraction:
            self.motion.setStartValue(self.fraction)
            self.motion.setEndValue(fraction)
            self.motion.start()
        else:
            self.advance(fraction)

    def set_theme(self,key):
        self.theme=THEMES[key]
        self.pix=art(key)
        self.update()
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
        path=QPainterPath();path.addRoundedRect(QRectF(self.rect()),17,17);p.setClipPath(path)
        t=self.theme
        paint_art(p,QRectF(self.rect()),self.pix,t)
        def ink(x,y,s,px,color,bold=False):
            f=QFont('Microsoft YaHei');f.setPixelSize(px);f.setBold(bold);p.setFont(f);p.setPen(QColor(color));p.drawText(x,y,s)
        title,dates,n,total=self.info
        dx=20 if self.width()<705 else 28
        height=self.height()
        mini=height<145
        ink(dx,24 if mini else 31,f'✦   {t.region}  /  {t.name}  ·  {t.caption}',14,t.strong,True)
        ink(dx-1,55 if mini else 72,title,25 if mini else 30,t.ink,True)
        ink(dx,78 if mini else 100,dates,13 if self.width()<705 else 14,t.muted)
        if height>=170 and self.split:
            ink(dx,126,self.split,13,t.muted)
        y=height-(25 if mini else 29)
        length=max(109,min(183,self.width()//5))
        p.setPen(Qt.NoPen);p.setBrush(QColor(t.track));p.drawRoundedRect(dx,y,length,7,3.5,3.5)
        if self.fraction:
            width=max(6,round(length*self.fraction))
            p.setBrush(QColor(t.accent));p.drawRoundedRect(dx,y,width,7,3.5,3.5)
            if self.spark:
                progress=self.motion.currentTime()/self.motion.duration()
                for sx,sy,scale in ((-14,-12,4),(3,-19,6),(11,-8,3)):
                    p.save()
                    p.translate(dx+width+sx*progress,y+sy*progress)
                    p.setOpacity(1-progress*progress)
                    p.setBrush(QColor(t.glint if sx<0 else t.accent))
                    p.scale(scale,scale)
                    p.drawPolygon(QPolygonF([QPointF(a,b) for a,b in [(0,-1),(.24,-.24),(1,0),(.24,.24),(0,1),(-.24,.24),(-1,0),(-.24,-.24)]]))
                    p.restore()
        caption='已完成  %d / %d'%(n,total) if total else '还没有任务'
        if n and n==total:caption=f'全部完成  {n} / {total}'
        ink(dx+length+14,y+9,caption,13,t.strong,True)

class Window(Centre,Workspace,QMainWindow):
    def __init__(self,store,test=False):
        super().__init__()
        self.st=store;self.test=test;self.today=date.today();self.week=mon(self.today);self.pick=-1
        self.dragging=False
        self.setWindowTitle(APP+'  ·  周计划  v1.4.0');self.setMinimumSize(640,510)
        self._prior_max=False;self._wide=False;self._animate_next=False
        self.resize(1010,min(820,QApplication.primaryScreen().availableGeometry().height()-65))
        root=QWidget();root.setObjectName('base');self.setCentralWidget(root)
        layout=QHBoxLayout(root);layout.setContentsMargins(0,0,0,0);layout.setSpacing(0)
        self.banner=Banner()
        self.sidebar=rail(self,lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(store.folder))))
        layout.addWidget(self.sidebar)
        w=QWidget();layout.addWidget(w,1)
        b=box(w,20,11);self.content_layout=b
        b.addWidget(self.banner)
        self.sound=DuckSound(self)
        self.sync_audio()
        key=store.data.get('theme','ganyu')
        if not isinstance(key,str) or key not in THEMES or art(key).isNull():
            key=next((k for k in THEMES if not art(k).isNull()),'ganyu')
        self.apply_theme(key)
        h=row(b);h.setSpacing(6)
        self.prev_btn=button('‹  上一周',lambda:self.jump(-1),'small')
        self.next_btn=button('下一周  ›',lambda:self.jump(1),'small')
        h.addWidget(self.prev_btn)
        h.addWidget(button('本周',lambda:self.jump(0),'small'));h.addWidget(self.next_btn)
        self.month_btn=button('月历',self.calendar,'small')
        self.month_btn.setToolTip('月历与课表  Ctrl+M')
        h.addWidget(self.month_btn)
        self.find_btn=button('搜索',self.open_search,'small')
        self.find_btn.setToolTip('查找任务  Ctrl+F')
        h.addWidget(self.find_btn)
        h.addStretch()
        self.pending=QCheckBox('只看未完成');self.pending.toggled.connect(self.refresh)
        h.addWidget(self.pending)
        h.addSpacing(5)
        h.addWidget(button('＋  新任务',self.edit,'main'))
        self.filters=QWidget()
        fh=QHBoxLayout(self.filters);fh.setContentsMargins(0,0,0,0);fh.setSpacing(9)
        self.query=QLineEdit()
        self.query.setPlaceholderText('输入关键词，筛选当前周或日期的任务')
        self.query.setClearButtonEnabled(True)
        self.query.textChanged.connect(lambda _:self.refresh())
        fh.addWidget(self.query,1)
        self.kind=QComboBox();self.kind.addItems(['全部类别','必做','弹性'])
        self.kind.currentIndexChanged.connect(lambda _:self.refresh())
        fh.addWidget(self.kind)
        self.hits=label('','dayCount');fh.addWidget(self.hits)
        self.filters.hide();b.addWidget(self.filters)
        h=row(b);h.setSpacing(6);self.days=[]
        for i in range(-1,7):
            bt=DayButton(self,i)
            bt.setCheckable(True);bt.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
            h.addWidget(bt,1);self.days.append(bt)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff);b.addWidget(self.scroll,1)
        h=row(b);self.status=label('','dayCount');h.addWidget(self.status,1)
        self.audio_state=button('',self.audio_settings,'link')
        self.init_centre()
        h.addWidget(self.focus_btn)
        h.addWidget(self.audio_state)
        self.screen_btn=button('全屏',self.toggle_screen,'link')
        self.screen_btn.setToolTip('F11 切换全屏，Esc 退出全屏')
        h.addWidget(self.screen_btn)
        for seq,fn in [('F11',self.toggle_screen),('Ctrl+F',self.open_search),
                       ('Ctrl+M',self.calendar),('Ctrl+N',self.edit),('Ctrl+T',self.show_today),('Esc',self.escape_view)]:
            sc=QShortcut(QKeySequence(seq),self)
            sc.activated.connect(fn)
        self.motion_enabled=store.data.get('motion',True)
        self.sync_audio()
        self.sidebar.findChild(QPushButton).setToolTip('返回本周  ·  Ctrl+T 查看今天')
        self.adjust_layout()
        self.tray=QSystemTrayIcon(self.windowIcon(),self);m=QMenu(self)
        m.addAction('打开周计划',self.front);m.addAction('提醒设置',self.showSettings);m.addSeparator();m.addAction('退出原神周记',QApplication.quit)
        m.insertAction(m.actions()[1],QAction('学习中心',self,triggered=self.centre))
        self.tray.setContextMenu(m);self.tray.setToolTip(APP+' · 双击打开周计划')
        self.tray.activated.connect(lambda reason:self.front() if reason in (QSystemTrayIcon.Trigger,QSystemTrayIcon.DoubleClick) else None)
        self.hiddenOnce=False;self.popup=None
        if not test:self.tray.show()
        self.update_quiet(datetime.now())
        self.desk=Desk(self)
        self.sync_widget()
        self.widget_clock=QTimer(self)
        self.widget_clock.timeout.connect(self.sync_widget)
        self.widget_clock.start(1000)
        self.clock=QTimer(self);self.clock.timeout.connect(self.tick)
        if not test:self.clock.start(30000)
        self.refresh()
    def sync_widget(self):
        if hasattr(self,'desk'):
            self.desk.sync()

    def open_search(self):
        if not self.filters.isHidden() and self.sender() is self.find_btn:
            self.clear_search()
            return
        self.filters.show()
        self.find_btn.setText('收起')
        self.query.setFocus()
        self.query.selectAll()
        self.refresh(True)

    def clear_search(self):
        self.filters.hide()
        self.find_btn.setText('搜索')
        self.query.clear()
        self.kind.setCurrentIndex(0)
        self.refresh()

    def show_today(self):
        self.clear_search()
        self.pending.setChecked(False)
        self.week=mon(date.today())
        self.select(date.today().weekday())

    def escape_view(self):
        if not self.filters.isHidden():
            self.clear_search()
        elif self.isFullScreen():
            self.toggle_screen()

    def toggle_screen(self):
        if self.isFullScreen():
            if self._prior_max:self.showMaximized()
            else:self.showNormal()
        else:
            self._prior_max=self.isMaximized()
            self.showFullScreen()
        self.screen_btn.setText('退出全屏' if self.isFullScreen() else '全屏')

    def changeEvent(self,event):
        super().changeEvent(event)
        if event.type()==QEvent.WindowStateChange and hasattr(self,'screen_btn'):
            self.screen_btn.setText('退出全屏' if self.isFullScreen() else '全屏')

    def adjust_layout(self):
        short=self.height()<680
        narrow=self.width()<930
        compact=self.width()<775 or self.height()<570
        self.prev_btn.setText('‹' if self.width()<855 else '‹  上一周')
        self.next_btn.setText('›' if self.width()<855 else '下一周  ›')
        self.prev_btn.setToolTip('上一周')
        self.next_btn.setToolTip('下一周')
        self.sidebar.setFixedWidth(62 if compact else 158 if narrow else 184)
        for title in self.sidebar.findChildren(QLabel):
            if title.objectName() in ('railTitle','logo'):
                title.setVisible(not compact)
        self.sidebar.layout().setContentsMargins(7 if compact else 11,12 if compact else 18,7 if compact else 11,10)
        self.sidebar.layout().itemAt(0).layout().setContentsMargins(9,0,0,4)
        self.screen_btn.setToolTip('F11 切换全屏，Esc 返回。Ctrl+T 查看今天。')

        for widget in self.nav:
            widget.setFixedHeight(30 if compact and self.height()<570 else 30 if short else 35 if self.height()<770 else 40)
        self.content_layout.setContentsMargins(14 if narrow else 22,12 if short else 18,14 if narrow else 22,7)
        self.content_layout.setSpacing(7 if short else 11)
        self.banner.setFixedHeight(122 if short else 157 if narrow else 176 if self.height()<860 else 192)
        wide=self.width()>=1320
        if wide!=self._wide:
            self._wide=wide
            QTimer.singleShot(0,self.reflow)
    def reflow(self):
        self.refresh(True)


    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'content_layout'):
            self.adjust_layout()

    def sync_audio(self):
        cfg=self.st.data
        enabled=cfg.get('click_sound',True) and cfg.get('click_volume',35)>0
        mute=bool(quiet_at(datetime.now(),cfg))
        self.sound_button.symbol='speaker' if enabled and not mute else 'mute'
        self.sound_button.update()
        msg='课表静音中' if mute else '小黄鸭  ·  '+str(cfg.get('click_volume',35))+'%' if enabled else '点击已静音'
        self.sound_button.setToolTip('点击音效 · '+msg)
        if hasattr(self,'audio_state'):
            self.audio_state.setText(msg)
            self.audio_state.setToolTip('调整点击音效')

    def audio_settings(self):
        dlg,b=modal(self,'点击音效',435)
        cfg=self.st.data
        h=row(b)
        pic=label('');pic.setPixmap(svg_image(DUCK,136).scaled(68,68,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        h.addWidget(pic)
        col=QVBoxLayout();col.setSpacing(4)
        col.addWidget(label('小黄鸭  ·  嘎叽','dayTitle'))
        col.addWidget(label('短促的橡皮鸭声，连续点击不会叠音。','hint'))
        h.addLayout(col,1)
        enabled=QCheckBox('开启按钮和勾选音效')
        enabled.setSizePolicy(QSizePolicy.Maximum,QSizePolicy.Fixed)
        enabled.setChecked(cfg.get('click_sound',True))
        b.addWidget(enabled)
        line=row(b)
        line.addWidget(label('音量'))
        volume=QSlider(Qt.Horizontal);volume.setRange(0,100);volume.setValue(cfg.get('click_volume',35))
        line.addWidget(volume,1)
        value=label('','soundValue');value.setMinimumWidth(49);value.setAlignment(Qt.AlignRight|Qt.AlignVCenter);line.addWidget(value)
        message=label('','hint',True);b.addWidget(message)
        def update():
            muted=bool(quiet_at(datetime.now(),self.st.data))
            value.setText(str(volume.value())+'%')
            volume.setEnabled(enabled.isChecked())
            preview.setEnabled(enabled.isChecked() and volume.value()>0 and not muted)
            message.setText('课表静音中，结束后可以试听。' if muted else
                            self.sound.failure or '只调整本程序。课表免打扰期间自动静音。')
        def commit():
            self.st.data.update(click_sound=enabled.isChecked(),click_volume=volume.value())
            if self.save():
                self.sync_audio()
                dlg.accept()
        def listen():
            self.sound.play(volume.value())
            update()
        h=row(b)
        preview=button('试听',listen)
        h.addWidget(preview);h.addStretch();h.addWidget(button('取消',dlg.reject));h.addWidget(button('保存音效',commit,'main'))
        for bt in dlg.findChildren(QAbstractButton):
            bt.setProperty('noDuck',True)
        enabled.toggled.connect(update);volume.valueChanged.connect(update)
        timer=QTimer(dlg);timer.timeout.connect(update);timer.start(1500)
        update();dlg.exec_();timer.stop();dlg.deleteLater()

    def apply_theme(self,key):
        self.theme_key=key
        self.banner.set_theme(key)
        app=QApplication.instance()
        palette=app.palette()
        palette.setColor(QPalette.Highlight,QColor(THEMES[key].accent))
        app.setPalette(palette)
        app.setStyleSheet(STYLE.substitute(vars(THEMES[key])))
        if getattr(self,'popup',None) and self.popup.isVisible():
            pic=self.popup.findChild(QLabel,'reminderArt')
            if pic:pic.setPixmap(self.banner.pix.scaledToWidth(373,Qt.SmoothTransformation))

    def choose_theme(self):
        original=self.theme_key
        dlg,b=modal(self,'角色主题',476)
        b.setSpacing(10)
        b.setContentsMargins(18,16,18,16)
        screen=self.screen().availableGeometry()
        dlg.resize(min(1030,screen.width()-36),min(706,screen.height()-58))
        filters=row(b)
        region=QComboBox()
        region.addItems(['全部地区']+list(dict.fromkeys(t.region for t in THEMES.values())))
        region.setAccessibleName('按地区筛选角色')
        filters.addWidget(region)
        filters.addStretch()
        filters.addWidget(label(f'{len(THEMES)} 位角色  ·  点击预览，应用后同步提醒弹窗','hint'))
        motion=QCheckBox('勾选时显示进度动画和星光')
        motion.setChecked(self.motion_enabled)
        motion.setSizePolicy(QSizePolicy.Maximum,QSizePolicy.Fixed)
        status=label('当前使用  ·  '+THEMES[original].name,'hint')
        def preview(key):
            self.apply_theme(key)
            status.setText(('当前使用' if key==original else '正在预览')+'  ·  '+THEMES[key].name)
        gallery=Gallery(original,preview)
        region.currentIndexChanged.connect(lambda i:gallery.arrange(region.currentText() if i else '全部'))
        b.addWidget(gallery,1)
        QTimer.singleShot(0,gallery.reveal)
        b.addWidget(motion)
        h=row(b)
        h.addWidget(status)
        h.addStretch()
        h.addWidget(button('取消',dlg.reject))
        def commit():
            if self.theme_key!=original or motion.isChecked()!=self.motion_enabled:
                self.st.data['theme']=self.theme_key
                self.st.data['motion']=motion.isChecked()
                if not self.save():
                    dlg.reject()
                    return
                self.motion_enabled=motion.isChecked()
            dlg.accept()
        h.addWidget(button('应用主题',commit,'main'))
        if dlg.exec_()!=QDialog.Accepted and self.theme_key!=original:
            self.apply_theme(original)
        dlg.deleteLater()

    def front(self):
        if self.isMinimized():self.setWindowState(self.windowState() & ~Qt.WindowMinimized)
        self.show();self.raise_();self.activateWindow()
    def showSettings(self):self.front();self.settings()
    def closeEvent(self,e):
        if self.test:return
        if QSystemTrayIcon.isSystemTrayAvailable():
            e.ignore();self.hide()
            if not self.hiddenOnce:
                self.hiddenOnce=True;self.tray.showMessage(APP,'仍在托盘中运行。点击图标打开，右键可完全退出。')
        else: QApplication.quit()
    def save(self):
        try:self.st.save();return True
        except Exception as e:
            QMessageBox.warning(self,'保存失败','本次修改没有保存。请检查数据目录。\n'+str(e));return False
    def select(self,i):self.pick=i;self.refresh()
    def jump(self,n):
        self.week=self.week+timedelta(7*n) if n else mon(date.today());self.select(-1)
    def weekly(self):
        return sorted([t for t in self.st.data['tasks'] if mon(day(t['day']))==self.week],key=task_order)
    def refresh(self,keep=False):
        pos=self.scroll.verticalScrollBar().value() if keep else 0
        tasks=self.weekly();done=sum(t['done'] for t in tasks)
        title='本周计划' if self.week==mon(date.today()) else '下周计划' if self.week==mon(date.today())+timedelta(7) else '每周计划'
        parts=[]
        for kind in ('必做','弹性'):
            matching=[t for t in tasks if t['kind']==kind]
            if matching:parts.append(f"{kind}  {sum(t['done'] for t in matching)} / {len(matching)}")
        self.banner.split='    ·    '.join(parts)
        self.banner.progress((title,span(self.week),done,len(tasks)),self._animate_next)
        self._animate_next=False
        for i,bt in enumerate(self.days,-1):
            d=self.week+timedelta(i);bt.setChecked(i==self.pick)
            count=sum(x['day']==str(d) for x in tasks)
            bt.setText('整周' if i<0 else ('今天' if d==date.today() else '周'+WD[i])+'  '+str(d.day))
            now=(i>=0 and d==date.today())
            if bt.property('today')!=now:
                bt.setProperty('today',now);bt.style().unpolish(bt);bt.style().polish(bt)
            bt.setToolTip('全部任务' if i<0 else f'{d}   {count} 项任务  ·  拖到这里改期')
        pane=QWidget();pane.setObjectName('items');b=box(pane,2,7)
        moved=transfers(self.st.data["tasks"])
        subset=[x for x in tasks if (self.pick<0 or day(x['day']).weekday()==self.pick) and not(self.pending.isChecked() and state(x,moved))]
        query=self.query.text().strip().casefold()
        if query:subset=[t for t in subset if query in t['title'].casefold()]
        if self.kind.currentIndex()>0:
            subset=[t for t in subset if t['kind']==self.kind.currentText()]
        self.hits.setText(f'{len(subset)} 项')
        prev=None
        groups={}
        for t in subset:
            groups.setdefault(t['day'],[]).append(t)
        dual=self._wide and len(groups)>1
        if dual:
            cols=row(b);cols.setSpacing(18)
            sections=[QVBoxLayout(),QVBoxLayout()]
            for part in sections:
                part.setSpacing(8);cols.addLayout(part,1)
            divide=min(range(1,len(groups)),key=lambda i:abs(sum(len(g)+.65 for g in list(groups.values())[:i])-(len(subset)+.65*len(groups))/2))
        for t in subset:
            d=day(t['day'])
            if d!=prev:
                series=groups[t['day']]
                open_count=sum(not state(task,moved) for task in series)
                parent=sections[int(list(groups).index(t['day'])>=divide)] if dual else b
                header=row(parent)
                header.addWidget(label(('今天  ·  ' if d==date.today() else '')+lineDate(d),'dayTitle'))
                header.addStretch()
                header.addWidget(label(f'{open_count} 项待办' if open_count else '已处理','dayCount'))
                group=QFrame();group.setObjectName('taskGroup')
                group_layout=box(group,3,0);parent.addWidget(group);prev=d
            else:
                divider=QFrame();divider.setObjectName('divider');divider.setFixedHeight(1)
                group_layout.addWidget(divider)
            card=TaskRow(self,t);card.setObjectName('taskRow');h=QHBoxLayout(card);h.setContentsMargins(6,8,6,8);h.setSpacing(6)
            disposition=state(t,moved) if not t['done'] else ''
            if not disposition and not t['done']:h.addWidget(Grip(self,t))
            cb=Tick(self);cb.setChecked(t['done']);cb.setCursor(Qt.PointingHandCursor);cb.setAccessibleName(t['title']);cb.setToolTip('勾选完成，再点取消')
            cb.clicked.connect(lambda v,t=t:self.mark(t,v));h.addWidget(cb)
            if disposition:
                cb.hide()
                h.addWidget(label(disposition,'hint'))
            if t.get('origin') and (t['done'] or t['id'] in moved):
                h.addWidget(label('结转','hint'),0,Qt.AlignVCenter)
            h.addWidget(label(t['kind'],'required' if t['kind']=='必做' else 'extra'),0,Qt.AlignVCenter)
            display=re.sub(r'([a-zA-Z0-9_./-]{16})(?=[a-zA-Z0-9_./-]{4})',r'\1'+chr(0x200b),t['title'])
            title=label(display,'taskDone' if t['done'] else 'taskPast' if disposition else 'taskName',True)
            title.setToolTip(t['title'])
            title.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
            title.setTextInteractionFlags(Qt.TextSelectableByMouse)
            body=QVBoxLayout()
            body.setSpacing(2)
            body.addWidget(title)
            due_text,color=deadline_info(t,date.today()) if not disposition else ('','')
            detail='   ·   '.join(x for x in [t.get('cycle'),due_text] if x)
            if detail:
                badge=label(detail,'dayCount',True)
                badge.setToolTip('截止日期  '+t['deadline'] if due_text else '独立的重复任务')
                if color:badge.setStyleSheet('font-weight:bold;color:'+color)
                body.addWidget(badge)
            h.addLayout(body,1)
            if t['id'] in moved:
                h.addWidget(button('撤回结转',lambda uid=t['id'],child=moved[t['id']]['id']:self.recall(uid,child),'link'))
            elif t.get('origin') and not t['done']:
                h.addWidget(button('撤回结转',lambda uid=t['origin'],child=t['id']:self.recall(uid,child),'link'))
            if disposition and t['id'] not in moved:
                h.addWidget(button('查看结转',self.rollover,'link'))
            elif not disposition:
                if re.search(r'论文|阅读|速览|简读|精读|文献|方向\s*[ABC]|TTS',t['title'],re.I):
                    h.addWidget(button('记阅读',lambda t=t:self.reading(t),'link'))
                h.addWidget(button('编辑',lambda t=t:self.edit(t),'link'))
            group_layout.addWidget(card)
        if dual:
            for part in sections:part.addStretch()
        if not subset:
            b.addStretch()
            msg='这一页没有待处理的任务。' if any(self.pick<0 or day(x['day']).weekday()==self.pick for x in tasks) else '还没安排任务，先给自己留一点余地。'
            if query or self.kind.currentIndex():msg='当前范围没有匹配的任务，试试更换关键词或日期。'
            z=label(msg);z.setAlignment(Qt.AlignCenter);b.addWidget(z)
            h=row(b);h.addStretch();h.addWidget(button('从 Codex 导入',self.importer));h.addWidget(button('＋  写一项计划',self.edit,'main'));h.addStretch()
        b.addStretch();self.scroll.setWidget(pane)
        if pos:QTimer.singleShot(0,lambda:self.scroll.verticalScrollBar().setValue(pos))
        cfg=self.st.data
        self.sync_audio()
        self.sync_widget()
        self.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.status.setText(('提醒  '+'  ·  '.join('%02d:00'%i for i in range(cfg['start'],cfg['end'],5)) if cfg['enabled'] else '已关闭提醒')+'     |     '+('随登录启动' if not self.test and boot() else '手动启动')+'     |     本地保存')
    def mark(self,t,v):
        credit(t,v,self.theme_key)
        self._animate_next=self.save() and self.motion_enabled
        self.refresh(True)
    def calendar(self):
        dlg=MonthView(self)
        dlg.exec_()
        dlg.deleteLater()

    def edit(self,t=None):
        edit_task(self,t)

    def importer(self):
        dlg,b=modal(self,'导入周计划',640)
        b.addWidget(label('打开 Codex 生成的 Markdown，或直接粘贴内容。只写星期时，按当前选中的周识别。','hint',True))
        h=row(b);filelabel=label(span(self.week),'hint')
        inp=QPlainTextEdit();inp.setPlaceholderText('## 周一\n- [ ] 复习数理统计\n- [ ] 【弹性】阅读论文\n\n也可以使用带日期的 Markdown 计划表。');inp.setMaximumHeight(112)
        anchor=[self.week];preview=QListWidget();preview.setMinimumHeight(180);preview.setWordWrap(True);preview.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        note=label('','hint',True);batch=[]
        def read():
            path,_=QFileDialog.getOpenFileName(dlg,'打开计划',str(BASE.parent),'周计划 (*.md *.txt)')
            if not path:return
            try:
                m=re.search(r'20\d{2}-\d{2}-\d{2}',Path(path).stem)
                anchor[0]=day(m[0]) if m else self.week
                if Path(path).stat().st_size>1000000:raise ValueError('文件过大，请仅粘贴计划部分。')
                body=Path(path).read_text(encoding='utf-8-sig')
                filelabel.setText(span(mon(anchor[0])));inp.setPlainText(body)
            except Exception as e:QMessageBox.warning(dlg,'无法读取',str(e))
        h.addWidget(button('选择文件',read));h.addWidget(filelabel);h.addStretch();b.addWidget(inp)
        b.addWidget(label('预览  ·  勾选要导入的任务'));b.addWidget(preview);b.addWidget(note)
        def calculate():
            preview.clear();batch.clear();ok.setEnabled(False)
            try:ls,skip=parse(inp.toPlainText(),anchor[0])
            except ValueError:note.setText('日期不正确，请检查月份和日号。');return
            batch.extend(merge(self.st.data['tasks'],ls))
            for t in batch:
                entry=QListWidgetItem(t['day']+'   '+t['kind']+(' · 已完成' if t['done'] else '')+'    '+t['title'])
                entry.setCheckState(Qt.Checked);preview.addItem(entry)
            ok.setEnabled(bool(batch))
            note.setText(f'可导入 {len(batch)} 项，跳过重复 {len(ls)-len(batch)} 项。'+(f'另有 {len(skip)} 项缺少日期。' if skip else '')+'仅识别日期下的勾选项或任务表格。请核对日期与内容。')
        def commit():
            new=[v for i,v in enumerate(batch) if preview.item(i).checkState()==Qt.Checked]
            if not new:return QMessageBox.information(dlg,'未选任务','请至少勾选一项。')
            self.st.data['tasks'].extend(new)
            if self.save():
                self.week=mon(day(new[0]['day']));self.pending.setChecked(False);self.clear_search();dlg.accept()
            self.select(-1)
        h=row(b);h.addStretch();h.addWidget(button('取消',dlg.reject));ok=button('合并选中任务',commit,'main');h.addWidget(ok)
        inp.textChanged.connect(calculate);calculate();dlg.resize(680,555);dlg.exec_()
    def output(self):
        if not self.weekly():return QMessageBox.information(self,APP,'本周还没有任务。')
        path,_=QFileDialog.getSaveFileName(self,'导出本周计划',str(BASE.parent/('周计划-'+str(self.week)+'.md')),'Markdown (*.md)')
        if path:
            try:Path(path).write_text('# '+span(self.week)+'\n\n'+export(self.weekly(),self.st.data['tasks'])+'\n',encoding='utf-8')
            except Exception as e:QMessageBox.warning(self,APP,str(e))
    def settings(self):
        dlg,b=modal(self,'提醒设置')
        cfg=self.st.data
        startup=QCheckBox('登录 Windows 后自动在托盘运行');before=False if self.test else boot();startup.setChecked(before)
        b.addWidget(startup);enable=QCheckBox('每隔 5 小时弹窗提醒');enable.setChecked(cfg['enabled']);b.addWidget(enable)
        h=row(b);start=QSpinBox();end=QSpinBox()
        for z,title,v,lo,hi in [(start,'首次提醒',cfg['start'],0,23),(end,'停止提醒',cfg['end'],1,24)]:
            h.addWidget(label(title));z.setRange(lo,hi);z.setSuffix(' 时');z.setValue(v);h.addWidget(z,1)
        times=label('','hint');b.addWidget(times)
        def hint():times.setText('  ·  '.join('%02d:00'%i for i in range(start.value(),end.value(),5)) or '停止时间须晚于开始时间')
        start.valueChanged.connect(hint);end.valueChanged.connect(hint);hint()
        b.addWidget(label('提醒本周截至今天的待办，以及所有逾期、今天或明天截止的待办。休眠或错过多个时段后，在提醒时间内只补最近一次。关窗口后仍在托盘运行，右键托盘图标可退出。','hint',True))
        def apply():
            if end.value()<=start.value():return QMessageBox.warning(dlg,APP,'请调整提醒时间。')
            try:
                if not self.test and before!=startup.isChecked():boot(startup.isChecked())
            except Exception as e:return QMessageBox.warning(dlg,'无法调整开机启动',str(e))
            cfg.update(enabled=enable.isChecked(),start=start.value(),end=end.value(),snooze=0)
            if not self.save():
                if not self.test and before!=startup.isChecked():boot(before)
                dlg.reject();return
            self.refresh();dlg.accept()
        h=row(b);h.addWidget(button('预览弹窗',lambda:self.notify(True)));h.addStretch();h.addWidget(button('取消',dlg.reject));h.addWidget(button('保存设置',apply,'main'));dlg.exec_()
    def tick(self):
        if self.dragging:return
        now=datetime.now();cfg=self.st.data
        if self.today!=now.date():
            if self.week==mon(self.today):self.week=mon(now.date());self.pick=-1
            self.today=now.date();self.refresh()
        self.sync_audio()
        if self.update_quiet(now):return
        slot=due(now,cfg)
        if not slot or QApplication.activeModalWidget():return
        if self.popup and self.popup.isVisible():return
        if cfg['snooze'] and time.time()<cfg['snooze']:return
        if cfg['slot']==slot and not cfg['snooze']:return
        cfg.update(slot=slot,snooze=0)
        if self.save() and reminders(cfg['tasks'],self.today):self.notify()
    def notify(self,preview=False):
        if self.popup:
            try:self.popup.close();self.popup.deleteLater();self.popup=None
            except RuntimeError:pass
        current=reminders(self.st.data['tasks'],date.today())
        pop=QDialog(QApplication.activeModalWidget() or self,Qt.Tool|Qt.WindowStaysOnTopHint|Qt.WindowCloseButtonHint)
        if not preview or self.test:self.popup=pop
        pop.setWindowTitle(APP+(' · 预览' if preview else ' · 计划提醒'));pop.setFixedWidth(405)
        b=box(pop,16,10)
        pic=QLabel();pic.setObjectName('reminderArt');pic.setPixmap(self.banner.pix.scaledToWidth(373,Qt.SmoothTransformation));b.addWidget(pic)
        b.addWidget(label(f'还有 {len(current)} 项计划待完成' if current else '今天的计划都处理好了','big'))
        for t in current[:3]:
            desc,color=deadline_info(t,date.today())
            entry=label((desc+'  ·  ' if desc else '·  ')+t['title'][:39]+('…' if len(t['title'])>39 else ''),'',True)
            if color:entry.setStyleSheet('color:'+color)
            b.addWidget(entry)
        def later():
            if not preview:
                self.st.data['snooze']=time.time()+900;self.save()
            pop.close()
        def showlist():
            pop.close()
            if not preview:
                self.clear_search()
                self.week=mon(day(current[0]['day'])) if current else mon(date.today())
                self.select(-1)
                self.pending.setChecked(True)
                self.front()
        h=row(b);h.addWidget(button('15 分钟后提醒',later));h.addWidget(button('知道了',pop.close));h.addWidget(button('看计划',showlist,'main'))
        if date.today().weekday()==6 and current and not preview:
            def weekend():
                pop.close()
                self.jump(0)
                self.front()
                self.rollover()
            b.addWidget(button('周日整理  ·  处理未完成任务',weekend))
        pop.adjustSize();r=QApplication.primaryScreen().availableGeometry()
        pop.move(r.right()-pop.width()-22,r.bottom()-pop.height()-50);pop.show();pop.raise_()
        if preview and not self.test:pop.exec_()
        QTimer.singleShot(120000,pop.close)
def run():
    import hashlib
    location=Path(os.environ['LOCALAPPDATA'])/'GanyuWeek'
    location.mkdir(parents=True,exist_ok=True)
    name='GanyuWeek-'+hashlib.sha256(str(location).encode()).hexdigest()[:16]
    guard=QLockFile(str(location/'instance.lock'));guard.setStaleLockTime(0)
    if not guard.tryLock(150):
        if '--quiet' not in sys.argv:
            c=QLocalSocket();c.connectToServer(name)
            if not c.waitForConnected(1800):QMessageBox.information(None,APP,'程序已启动或正在打开，请查看系统托盘。')
            c.disconnectFromServer()
        return
    server=QLocalServer();server.setSocketOptions(QLocalServer.UserAccessOption);server.listen(name)
    w=Window(Store(location))
    def oncall():
        c=server.nextPendingConnection()
        if c:c.disconnectFromServer();c.deleteLater()
        w.front()
    server.newConnection.connect(oncall)
    if '--quiet' not in sys.argv or not QSystemTrayIcon.isSystemTrayAvailable():w.show()
    else:QTimer.singleShot(10000,w.tick)
    QApplication.instance().exec_();server.close();guard.unlock()
if __name__=='__main__':
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
    import ctypes
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('Local.Genshin.WeeklyJournal')
    app=QApplication(sys.argv);app.setApplicationName(APP);app.setStyle('Fusion');app.setStyleSheet(CSS);app.setWindowIcon(QIcon(str(BASE/'journal.ico')))
    app.setQuitOnLastWindowClosed(False);QLocale.setDefault(QLocale(QLocale.Chinese))
    def failure(t,v,tb):
        QMessageBox.critical(None,APP,'发生错误，未重置已有数据。\n'+str(v))
    sys.excepthook=failure
    if '--check' in sys.argv:
        import tempfile
        with tempfile.TemporaryDirectory() as path:
            w=Window(Store(Path(path)),True)
            assert all(not art(k).isNull() for k in THEMES)
            assert not w.banner.pix.isNull()
            assert w.st.data['notes']==[] and w.st.data['courses']==[]
            assert not app.windowIcon().isNull()
            assert w.grab().width()>0
    else:run()
