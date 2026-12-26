"""Month agenda, task editing and drag targets for the weekly window."""
from datetime import date, timedelta
from PyQt5.QtCore import Qt, QDate, QMimeData, QTimer, QPoint, QRectF
from PyQt5.QtGui import QColor, QDrag, QPainter, QPen
from PyQt5.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QListWidget, QMessageBox, QPlainTextEdit, QPushButton, QSizePolicy, QVBoxLayout
)
from planner import day, item, mon
from growth import credit
from weekly import state, transfers, task_order
from workbench import btn, datebox, panel, row, text
from schedule import REPEATS, deadline_info, occurrences, removable_future, reposition, revise
from themes import THEMES

MIME = 'application/x-genshin-weekly-id'


class Grip(QLabel):
    def __init__(self, owner, task):
        super().__init__()
        self.host = owner
        self.uid = task['id']
        self.setFixedWidth(19)
        self.setAlignment(Qt.AlignCenter)
        self.setCursor(Qt.OpenHandCursor)
        self.setToolTip('拖到上方星期改期，拖到另一项的上半或下半调整顺序')
        self.setAccessibleName('移动 ' + task['title'])
        self.setStyleSheet('font-size:19px;color:'+THEMES[owner.theme_key].muted)
        self.start = None

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(THEMES[self.host.theme_key].muted))
        for y in (-6,0,6):
            for x in (6,12):
                p.drawEllipse(x-1,self.height()//2+y-1,3,3)

    def mousePressEvent(self, event):
        self.start = event.pos() if event.button() == Qt.LeftButton else None

    def mouseMoveEvent(self, event):
        if self.start is None or not event.buttons() & Qt.LeftButton:
            return
        if (event.pos()-self.start).manhattanLength() < QApplication.startDragDistance():
            return
        self.start = None
        drag = QDrag(self)
        mime = QMimeData()
        mime.setData(MIME, self.uid.encode())
        drag.setMimeData(mime)
        drag.setPixmap(self.parentWidget().grab().scaledToWidth(260, Qt.SmoothTransformation))
        drag.setHotSpot(QPoint(12,12))
        self.host.dragging = True
        try:
            drag.exec_(Qt.MoveAction)
        finally:
            self.host.dragging = False


class DropTarget:
    def dragEnterEvent(self, e):
        source = e.source()
        if isinstance(source, Grip) and source.host is self.host and e.mimeData().hasFormat(MIME):
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        side = 'bottom' if e.pos().y() >= self.height()/2 else 'top'
        color = THEMES[self.host.theme_key].accent
        edge = 'border-'+side if self.anchor else 'border'
        self.setStyleSheet(f'#{self.objectName()} {{ {edge}: 2px solid {color}; }}')
        e.acceptProposedAction()

    def dragLeaveEvent(self, e):
        self.setStyleSheet('')

    def dropEvent(self, e):
        self.setStyleSheet('')
        source = e.source()
        if not isinstance(source, Grip) or source.host is not self.host:
            return
        target = self.host.week + timedelta(days=self.offset)
        after = e.pos().y() >= self.height()/2
        host, uid, anchor = self.host, source.uid, self.anchor
        e.acceptProposedAction()
        # Rebuilding the pane inside dropEvent would destroy the active drag source.
        QTimer.singleShot(0, lambda: move_task(host, uid, target, anchor, after))


class TaskRow(DropTarget, QFrame):
    def __init__(self, host, task):
        super().__init__()
        self.host, self.anchor = host, task['id']
        self.offset = day(task['day']).weekday()
        self.setAcceptDrops(True)


class DayButton(DropTarget, QPushButton):
    def __init__(self, host, offset):
        super().__init__()
        self.host, self.offset, self.anchor = host, offset, None
        self.setAcceptDrops(offset >= 0)
        self.setCursor(Qt.PointingHandCursor)
        self.setObjectName('day')
        self.clicked.connect(lambda: host.select(offset))


def move_task(host, uid, target, anchor=None, after=False):
    try:
        tasks = host.st.data['tasks']
        result = reposition(tasks, uid, target, anchor, after)
    except ValueError as error:
        QMessageBox.information(host, '未移动任务', str(error))
        return
    if result is tasks:
        return
    host.st.data['tasks'] = result
    if host.save() and host.pick >= 0:
        host.pick = target.weekday()
    host.refresh(True)


def edit_task(host, task=None):
    dlg, b = panel(host, '编辑任务' if task else '添加任务', 528, 438)
    current = task or {}
    default = host.pick if host.pick >= 0 else (date.today().weekday() if mon(date.today())==host.week else 0)
    start = day(task['day']) if task else host.week + timedelta(days=default)
    title = QPlainTextEdit(current.get('title',''))
    title.setPlaceholderText('写下这件事，例如整理组会笔记')
    title.setMaximumHeight(94)
    b.addWidget(title,1)
    dt = datebox(start)
    kind = QComboBox()
    kind.addItems(['必做','弹性'])
    kind.setCurrentText(current.get('kind','必做'))
    row(b,text('计划日'),(dt,1),kind)
    has_due = QCheckBox('截止日期')
    has_due.setChecked(bool(current.get('deadline')))
    end = datebox(day(current.get('deadline') or str(start)))
    end.setEnabled(has_due.isChecked())
    row(b,has_due,(end,1),text('当天结束前'))
    rule = QComboBox()
    rule.addItems(REPEATS)
    until = datebox(start + timedelta(weeks=4))
    fixed = current.get('series') or current.get('origin')
    if fixed:
        b.addWidget(text('仅修改这一次。其他日期的重复任务保持原样。' if current.get('series')
                         else '这是一项结转任务，修改计划日不会改变原周记录。'))
    else:
        row(b,text('重复'),rule,text('至'),(until,1))
    hint = text('')
    b.addWidget(hint)

    def change():
        d = dt.date().toPyDate()
        repeating = rule.currentIndex() > 0
        until.setEnabled(repeating)
        until.setMinimumDate(dt.date())
        until.setMaximumDate(dt.date().addDays(366))
        if not has_due.isChecked():
            end.setDate(dt.date())
        if repeating:
            try:
                days = occurrences(d,rule.currentText(),until.date().toPyDate())
                desc = f'共 {len(days)} 次，分别勾选。'
                if has_due.isChecked():
                    desc += '每次截止日与计划日的间隔相同。'
                if rule.currentText() == '每月':
                    desc += '缺少该日的月份跳过。'
            except ValueError as error:
                desc = str(error)
        else:
            desc = '拖动和结转只改变计划日，截止日期不变。'
        if has_due.isChecked() and end.date() < dt.date():
            desc += ' 注意，计划日晚于截止日。'
        hint.setText(desc)

    has_due.toggled.connect(end.setEnabled)
    has_due.toggled.connect(change)
    for box in (dt,end,until):
        box.dateChanged.connect(change)
    rule.currentIndexChanged.connect(change)
    change()
    done = QCheckBox('已经完成' if fixed else '已经完成（批量新建时仅勾选首项）')
    done.setChecked(current.get('done',False))
    b.addWidget(done)

    def store():
        msg = ' '.join(title.toPlainText().splitlines()).strip()
        if not msg:
            return QMessageBox.warning(dlg,'缺少内容','先写下任务内容。')
        val = item(dt.date().toPyDate(),msg,kind.currentText(),done.isChecked())
        if has_due.isChecked():
            val['deadline'] = str(end.date().toPyDate())
        try:
            updated = revise(host.st.data['tasks'],task,val,rule.currentText(),until.date().toPyDate())
        except ValueError as error:
            return QMessageBox.warning(dlg,'请检查计划',str(error))
        first = updated[host.st.data['tasks'].index(task)] if task else updated[len(host.st.data['tasks'])]
        first['done'] = bool(task and task['done'])
        credit(first,done.isChecked(),host.theme_key)
        host.st.data['tasks'] = updated
        if not host.save():
            dlg.reject()
            host.refresh(True)
            return
        host.week = mon(day(val['day']))
        host.pending.setChecked(False)
        host.clear_search()
        host.select(-1)
        dlg.accept()

    def remove(future=False):
        ids = removable_future(host.st.data,task,date.today()) if future else {task['id']}
        if future:
            message = f'删除本次之后的 {len(ids)} 项待办？保留本次、过去、已处理和关联阅读的任务。'
        else:
            message = ('删除后原周的任务将恢复待办。' if task.get('origin') else '')+'确定只删除这一项？阅读记录保留。'
        if QMessageBox.question(dlg,'确认删除',message,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
            host.st.data['tasks'] = [t for t in host.st.data['tasks'] if t['id'] not in ids]
            if host.save():
                dlg.accept()
            else:
                dlg.reject()
            host.refresh()

    actions = []
    if task:
        actions.append(btn('删除本次',remove,'danger'))
        if removable_future(host.st.data,task,date.today()):
            actions.append(btn('停止后续重复',lambda:remove(True),'small'))
    row(b,*actions,None,btn('取消',dlg.reject),btn('保存',store,'main'))
    title.setFocus()
    dlg.exec_()
    dlg.deleteLater()


class MonthCell(QPushButton):
    """One date with a workload indicator and a separate deadline count."""
    def __init__(self, theme):
        super().__init__()
        self.theme = theme
        self.setAutoDefault(False)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(58,43)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)

    def paintEvent(self, event):
        if not hasattr(self,'when'):
            return
        t = self.theme
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        border = t.accent if self.active or self.hasFocus() else t.glint if self.underMouse() else t.line
        p.setPen(QPen(QColor(border),2 if self.active else 1))
        p.setBrush(QColor(t.soft if self.active or self.underMouse() else 'white' if self.current else t.base))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1,1,-1,-1),9,9)
        f = p.font()
        f.setPixelSize(14)
        f.setBold(True)
        p.setFont(f)
        today = self.when == date.today()
        if today:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t.accent))
            p.drawEllipse(6,4,23,23)
        p.setPen(QColor('white' if today else t.ink if self.current else t.muted))
        p.drawText(5,4,25,23,Qt.AlignCenter,str(self.when.day))
        if self.due:
            p.setPen(QColor('#b33b47'))
            f.setPixelSize(11)
            p.setFont(f)
            p.drawText(30,4,self.width()-36,21,Qt.AlignRight|Qt.AlignVCenter,'截 '+str(self.due))
        f.setPixelSize(12)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(t.strong if self.pending else t.secondary))
        msg = f'{self.pending} 待办' if self.pending else '已处理' if self.count else ''
        if self.classes:
            msg += (' · ' if msg and self.width()>96 else '') + ('课表' if not msg or self.width()>96 else '')
        p.drawText(9, self.height()-9, msg)


class MonthView(QDialog):
    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.setWindowTitle('月历 · 原神周记')
        self.resize(min(host.screen().availableGeometry().width()-30,950),
                    min(host.screen().availableGeometry().height()-60,775))
        self.chosen = host.week + timedelta(days=max(host.pick,0))
        if host.pick<0 and host.week == mon(date.today()):
            self.chosen = date.today()
        self.month = self.chosen.replace(day=1)
        b = QVBoxLayout(self)
        b.setContentsMargins(18,14,18,15)
        b.setSpacing(8)
        self.heading = text('','big')
        self.total = text('')
        row(b,self.heading,None,self.total,btn('‹ 上月',lambda:self.shift(-1),'small'),
            btn('今天',self.today,'small'),btn('下月 ›',lambda:self.shift(1),'small'))
        grid = QGridLayout()
        grid.setSpacing(4)
        b.addLayout(grid,5)
        for i,c in enumerate('一二三四五六日'):
            name = text('周'+c)
            name.setAlignment(Qt.AlignCenter)
            grid.addWidget(name,0,i)
        self.tiles = []
        for i in range(42):
            cell = MonthCell(THEMES[host.theme_key])
            cell.clicked.connect(lambda _,c=cell:self.choose(c.when))
            self.tiles.append(cell)
            grid.addWidget(cell,i//7+1,i%7)
        self.caption = text('','dayTitle')
        row(b,self.caption,None,text('截 = 未完成的截止任务'))
        self.agenda = QListWidget()
        self.agenda.setWordWrap(True)
        self.agenda.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.agenda.setMinimumHeight(72)
        self.agenda.itemDoubleClicked.connect(self.open_plan)
        self.agenda.setToolTip("双击任务可跳到它的计划日")
        b.addWidget(self.agenda,2)
        row(b,btn('关闭',self.reject),None,btn('查看当天',self.open_day),btn('＋ 当天新建',lambda:self.open_day(True),'main'))
        self.choose(self.chosen)

    def open_plan(self,entry):
        if entry.data(Qt.UserRole):
            self.chosen = day(entry.data(Qt.UserRole))
            self.open_day()

    def open_day(self,create=False):
        self.accept()
        self.host.week = mon(self.chosen)
        self.host.pending.setChecked(False)
        self.host.clear_search()
        self.host.select(self.chosen.weekday())
        if create:
            self.host.edit()

    def today(self):
        self.month = date.today().replace(day=1)
        self.choose(date.today())

    def shift(self,n):
        new = (self.month+timedelta(days=32 if n>0 else -1)).replace(day=1)
        if 1753 <= new.year <= 9998:
            self.month = new
            self.choose(new)

    def choose(self,selected):
        self.chosen = selected
        data = self.host.st.data
        tasks = data['tasks']
        moved = transfers(tasks)
        dates, limits = {}, {}
        for t in sorted(tasks,key=task_order):
            dates.setdefault(t['day'],[]).append(t)
            if t.get('deadline') and not state(t,moved):
                limits.setdefault(t['deadline'],[]).append(t)
        self.heading.setText(f'{self.month.year} 年 {self.month.month} 月')
        self.caption.setText(f'{selected.month} 月 {selected.day} 日  ·  周'+'一二三四五六日'[selected.weekday()])
        total = deadlines = 0
        self.agenda.clear()
        for i,c in enumerate(self.tiles):
            d = mon(self.month)+timedelta(days=i)
            planned = dates.get(str(d),[])
            due = limits.get(str(d),[])
            courses = sorted((r for r in data['courses'] if r['first']<=str(d)<=r['last']
                              and r['weekday']==d.weekday()),key=lambda r:r['start'])
            c.when, c.current, c.active = d, d.month==self.month.month, d==selected
            c.pending = sum(not state(t,moved) for t in planned)
            c.count, c.due, c.classes = len(planned),len(due),len(courses)
            if c.current:
                total += c.pending
                deadlines += c.due
            desc = f'{d}，{c.pending} 项待办，{c.due} 项截止，{c.classes} 个课表时段'
            c.setAccessibleName(desc)
            c.setToolTip(desc)
            c.update()
            if not c.active:
                continue
            for r in courses:
                self.agenda.addItem(f"课表    {r['start']} – {r['end']}    {r['title']}")
            for t in due:
                self.agenda.addItem('截止    '+t['title']+('    ·    当天计划' if t['day']==str(d) else '    ·    计划 '+t['day']))
                self.agenda.item(self.agenda.count()-1).setData(Qt.UserRole,t['day'])
                self.agenda.item(self.agenda.count()-1).setForeground(QColor('#b33b47'))
            for t in planned:
                if t in due:
                    continue
                status = state(t,moved) or t['kind']
                info = deadline_info(t,date.today())[0] if not state(t,moved) else ''
                self.agenda.addItem(status+'    '+t['title']+('    ·    '+info if info else ''))
                self.agenda.item(self.agenda.count()-1).setData(Qt.UserRole,t['day'])
        if not self.agenda.count():
            self.agenda.addItem('这一天还没有安排。')
        self.total.setText(f'{total} 项待办  ·  {deadlines} 项截止')
