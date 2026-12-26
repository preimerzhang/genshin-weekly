"""Progress is derived from stored facts. No click counters or background uploads."""
from datetime import date, datetime, timedelta
from html import escape
from PyQt5.QtCore import Qt, QPoint, QTimer, QRectF
from PyQt5.QtGui import QPainter, QColor, QPainterPath, QFont
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QGridLayout, QFrame, QCheckBox,
    QComboBox, QProgressBar, QApplication, QToolTip)
from themes import THEMES, art, paint_art
from weekly import state, transfers, task_order, quiet_at
from schedule import deadline_info
from workbench import btn, text, row
from planner import day, mon


def credit(task, checked, theme):
    """Only a newly checked task earns points. Repeated checks are idempotent."""
    if not checked:
        task.pop('done_theme',None)
    elif not task['done']:
        task['done_theme']=theme
    task['done']=checked


def affinity(data, hero):
    count=sum(t['done'] and t.get('done_theme')==hero for t in data['tasks'])
    seconds=sum(r['seconds'] for r in data.get('sessions',[]) if r.get('theme')==hero)
    xp=count*2+seconds//300
    level=min(10,1+xp//20)
    return level,xp,count,seconds//60


def milestones(data):
    sessions=data.get('sessions',[])
    days=sorted({day(r['day']) for r in sessions if r['seconds']>=60})
    best=run=0
    prev=None
    for d in days:
        run=run+1 if prev and d-prev==timedelta(days=1) else 1
        prev=d
        best=max(best,run)
    tasks=sum(t['done'] for t in data['tasks'])
    read={r['title'].strip().casefold() for r in data['notes'] if r['stage'] in ('已通读','已精读')}
    ideas=sum(m['kind']=='灵感库' for m in data.get('memos',[]))
    return [('启程','完成第一项任务',tasks,1),('持之以恒','累计完成 30 项任务',tasks,30),
            ('心无旁骛','累计专注 60 分钟',sum(r['seconds'] for r in sessions)//60,60),
            ('三日之约','连续三天各有一次至少 1 分钟的专注',best,3),
            ('细读有获','通读或精读五篇不同题名的论文',len(read),5),
            ('灵感手记','保存三条灵感',ideas,3)]


def today_list(data,today):
    moved=transfers(data['tasks'])
    return sorted((t for t in data['tasks'] if not state(t,moved) and t['day']==str(today)),
                  key=task_order)


def dashboard(host,tabs,page):
    box=page(tabs,'成长与挂件')
    select=QComboBox()
    for key,t in THEMES.items():
        select.addItem(t.name+'  ·  '+t.caption,key)
    select.setCurrentIndex(select.findData(host.theme_key))
    score=text('','logo')
    row(box,select,None,score)
    progress=QProgressBar()
    progress.setTextVisible(False)
    progress.setFixedHeight(9)
    progress.setRange(0,20)
    box.addWidget(progress)
    hint=text('')
    box.addWidget(hint)
    title=text('','dayTitle')
    box.addWidget(title)
    grid=QGridLayout()
    box.addLayout(grid,1)
    badges=[]
    for i in range(6):
        tile=QFrame()
        tile.setObjectName('row')
        col=QVBoxLayout(tile)
        name=text('','dayTitle')
        detail=text('')
        col.addWidget(name)
        col.addWidget(detail)
        badges.append((name,detail))
        grid.addWidget(tile,i//2,i%2)
    active=QCheckBox('显示桌面挂件')
    pinned=QCheckBox('置顶')
    hidden=QCheckBox('隐藏任务标题')
    settings=host.st.data.get('widget',{})
    active.setChecked(settings.get('enabled',False))
    pinned.setChecked(settings.get('pin',False))
    hidden.setChecked(settings.get('private',False))

    def save():
        cfg=host.st.data.setdefault('widget',{})
        cfg.update(enabled=active.isChecked(),pin=pinned.isChecked(),private=hidden.isChecked())
        if not host.save():
            cfg=host.st.data.get('widget',{})
            for cb,k in [(active,'enabled'),(pinned,'pin'),(hidden,'private')]:
                cb.setChecked(cfg.get(k,False))
        host.sync_widget()
    for check in (active,pinned,hidden):
        check.clicked.connect(save)
    row(box,active,pinned,hidden,None,btn('重置位置',lambda:host.desk.relocate(True)))
    box.addWidget(text('勾选任务 +2，专注累计每 5 分钟 +1。积分按角色分别结算。拖动挂件顶部可移动，课表免打扰时自动隐藏。'))

    def show():
        key=select.currentData()
        t=THEMES[key]
        level,xp,count,minutes=affinity(host.st.data,key)
        score.setText(f'好感度  Lv. {level}    ·    {xp} 点')
        progress.setStyleSheet('QProgressBar{background:'+t.soft+';border-radius:4px;}'
                               'QProgressBar::chunk{background:'+t.accent+';border-radius:4px;}')
        progress.setValue(20 if level==10 else xp%20)
        goal='已达到最高等级' if level==10 else f'距下一级还差 {20-xp%20} 点'
        hint.setText(f'{t.name}   ·   完成 {count} 项   ·   专注 {minutes} 分钟   ·   '+goal)
        achievements=milestones(host.st.data)
        title.setText('成就图鉴    '+str(sum(n>=goal for _,_,n,goal in achievements))+' / '+str(len(badges)))
        for (name,detail),(label,desc,value,target) in zip(badges,achievements):
            name.setText(('✦  ' if value>=target else '◇  ')+label+'    '+('已达成' if value>=target else f'{value} / {target}'))
            name.setStyleSheet('color:'+(t.strong if value>=target else t.muted))
            detail.setText(desc)

    select.currentIndexChanged.connect(show)
    tabs.currentChanged.connect(lambda _:show())
    refresh=QTimer(tabs)
    refresh.timeout.connect(lambda: show() if select.isVisible() else None)
    refresh.start(3000)
    show()


class Cover(QWidget):
    def __init__(self,desk):
        super().__init__()
        self.desk=desk
        self.drag=None
        self.setFixedHeight(87)
        self.setCursor(Qt.OpenHandCursor)
        self.setToolTip('拖动调整位置')
        self.stamp=''

    def paintEvent(self,event):
        host=self.desk.host
        theme=THEMES[host.theme_key]
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path=QPainterPath()
        path.addRoundedRect(QRectF(self.rect()),11,11)
        p.setClipPath(path)
        paint_art(p,QRectF(self.rect()),art(host.theme_key),theme)
        p.setPen(QColor(theme.strong))
        f=QFont('Microsoft YaHei UI')
        f.setPixelSize(13)
        f.setBold(True)
        p.setFont(f)
        p.drawText(13,26,self.stamp)
        f.setPixelSize(18)
        p.setFont(f)
        p.setPen(QColor(theme.ink))
        p.drawText(13,60,self.desk.summary)

    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:
            self.drag=e.globalPos()-self.desk.pos()
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self,e):
        if self.drag is not None and e.buttons() & Qt.LeftButton:
            self.desk.move(e.globalPos()-self.drag)

    def mouseReleaseEvent(self,e):
        if self.drag is not None:
            self.drag=None
            self.setCursor(Qt.OpenHandCursor)
            self.desk.remember()


class Desk(QWidget):
    def __init__(self,host):
        super().__init__(None,Qt.Tool|Qt.FramelessWindowHint)
        self.host=host
        if host.test:
            self.setAttribute(Qt.WA_DontShowOnScreen)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle('原神周记 · 今日')
        self.setFixedSize(312,208)
        self.summary=''
        box=QVBoxLayout(self)
        box.setContentsMargins(10,10,10,9)
        box.setSpacing(6)
        self.cover=Cover(self)
        box.addWidget(self.cover)
        self.next=text('','dayTitle')
        self.next.setWordWrap(False)
        self.next.setMinimumWidth(0)
        box.addWidget(self.next)
        self.info=text('')
        box.addWidget(self.info)
        row(box,btn('今日计划',self.view,'small'),None,btn('学习中心',host.centre,'small'),btn('隐藏',self.hide_desk,'link'))
        self.pin=False
        self.placed=False

    def view(self):
        self.host.show_today()
        self.host.front()

    def remember(self):
        self.host.st.data.setdefault('widget',{})['pos']=[self.x(),self.y()]
        self.host.save()
        self.relocate()

    def relocate(self,reset=False):
        cfg=self.host.st.data.setdefault('widget',{})
        if reset:
            cfg.pop('pos',None)
            self.host.save()
        pos=cfg.get('pos')
        screen=(QApplication.screenAt(QPoint(*pos)) if pos else None) or self.host.screen()
        rect=screen.availableGeometry()
        x,y=pos or [rect.right()-self.width()-20,rect.top()+40]
        self.move(max(rect.left(),min(x,rect.right()-self.width()+1)),
                  max(rect.top(),min(y,rect.bottom()-self.height()+1)))
        self.placed=True

    def hide_desk(self):
        self.host.st.data.setdefault('widget',{})['enabled']=False
        if self.host.save():
            self.hide()

    def closeEvent(self,event):
        # Qt may close all windows during shutdown. Preserve the startup preference.
        if event.spontaneous():
            self.hide_desk()
        event.accept()

    def sync(self):
        host=self.host
        data=host.st.data
        cfg=data.get('widget',{})
        if not cfg.get('enabled') or quiet_at(datetime.now(),data):
            if self.isVisible():
                QToolTip.hideText()
                self.hide()
            return
        if self.pin!=cfg.get('pin',False):
            self.pin=cfg.get('pin',False)
            self.setWindowFlag(Qt.WindowStaysOnTopHint,self.pin)
        if not self.placed:
            self.relocate()
        today=date.today()
        tasks=today_list(data,today)
        old=(self.summary,self.cover.stamp)
        self.summary=f'今日剩余 {len(tasks)} 项' if tasks else '今日暂无待办'
        theme=THEMES[host.theme_key]
        self.cover.stamp=theme.name+'   ·   Lv. '+str(affinity(data,host.theme_key)[0])
        if old!=(self.summary,self.cover.stamp):
            self.cover.update()
        name='任务标题已隐藏' if cfg.get('private') else tasks[0]['title'] if tasks else '可以休息一下了'
        self.next.setText(self.next.fontMetrics().elidedText(name,Qt.ElideRight,283))
        if cfg.get('private') and self.next.toolTip():
            QToolTip.hideText()
        self.next.setToolTip('' if cfg.get('private') else '<qt>'+escape(name)+'</qt>')
        time=host.focus_btn.text() if host.focus.duration else today.strftime('%m / %d')
        note=deadline_info(tasks[0],today)[0] if tasks else ''
        self.info.setText(time+('    ·    '+note if note else ''))
        if not self.isVisible():
            self.show()
