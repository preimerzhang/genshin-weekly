"""Learning centre. Timers keep running while the window is in the tray."""
from datetime import date, datetime, timedelta
from time import monotonic
from math import ceil
from pathlib import Path
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import (QApplication, QTabWidget, QWidget, QVBoxLayout, QComboBox,
    QSpinBox, QPushButton, QFileDialog, QMessageBox, QProgressBar, QListWidget, QFrame)
from weekly import entries, transfers, state, quiet_at
from workbench import panel, row, text, btn, weeklabel
from growth import dashboard
from research import board, notebook
from focus import Focus, stats, snapshot, read_backup, restore
from themes import THEMES


def page(tabs, name):
    w=QWidget()
    tabs.addTab(w,name)
    layout=QVBoxLayout(w)
    layout.setContentsMargins(18,16,18,16)
    layout.setSpacing(10)
    return layout


def duration(seconds):
    return f'{seconds//60} 分 {seconds%60:02d} 秒'


class Centre:
    def init_centre(self):
        self.focus=Focus()
        self.focus_btn=btn('番茄钟',self.centre,'link')
        self.focus_timer=QTimer(self)
        self.focus_timer.timeout.connect(self.advance_focus)
        self.focus_timer.start(500)
        self.focus_ui=None
        if not self.test:
            QApplication.instance().aboutToQuit.connect(self.finish_focus)

    def finish_focus(self):
        clock=self.focus
        if not clock.duration:
            return
        clock.last=None
        record=clock.record(date.today(),self.st.data.get('theme','ganyu'))
        if record:
            self.st.data.setdefault('sessions',[]).append(record)
            if not self.save():
                clock.elapsed=min(clock.elapsed,clock.duration-0.01)
                return
        self.focus=Focus()
        self.focus.hint=('已记录 '+duration(record['seconds']) if record else '计时已结束')
        self.show_focus()

    def advance_focus(self):
        clock=self.focus
        if clock.duration and clock.tick(monotonic()):
            self.finish_focus()
            if self.focus is not clock and not self.test and not quiet_at(datetime.now(),self.st.data):
                self.tray.showMessage('原神周记','休息结束' if clock.rest else '专注完成，记得休息一下。')
        if clock.duration or self.focus_ui:
            self.show_focus()

    def show_focus(self):
        c=self.focus
        remaining=ceil(c.duration-c.elapsed)
        stamp=f'{remaining//60:02d}:{remaining%60:02d}'
        paused=c.last is None
        self.focus_btn.setText(('暂停 ' if paused else '休息 ' if c.rest else '专注 ')+stamp
                               if c.duration else '番茄钟')
        if self.focus_ui:
            self.focus_ui(c,stamp,paused)

    def centre(self):
        d,b=panel(self,'学习中心',1050,680)
        tabs=QTabWidget()
        tabs.setStyleSheet('QTabWidget::pane{background:white;border:1px solid '+THEMES[self.theme_key].line+
            ';border-radius:12px;} QTabBar::tab{padding:9px 13px;border:none;background:transparent;} QTabBar::tab:selected{background:white;'
            'border-top-left-radius:8px;border-top-right-radius:8px;color:'+THEMES[self.theme_key].strong+';font-weight:bold;}')
        b.addWidget(tabs,1)
        focus=page(tabs,'番茄钟')
        tasks=QComboBox()
        tasks.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        tasks.addItem('自由专注',None)
        moved=transfers(self.st.data['tasks'])
        for t in entries(self.st.data['tasks'],self.week):
            if not state(t,moved):
                tasks.addItem(t['day'][5:]+'   '+t['title'],t)
        mins=QSpinBox()
        mins.setRange(1,180)
        mins.setValue(25)
        mins.setSuffix(' 分钟')
        row(focus,text('关联任务'),(tasks,1),mins)
        focus.addStretch()
        clock=text('')
        clock.setAlignment(Qt.AlignCenter)
        clock.setStyleSheet('font-size:64px;font-weight:bold;color:'+THEMES[self.theme_key].strong)
        focus.addWidget(clock)
        hint=text('')
        hint.setAlignment(Qt.AlignCenter)
        focus.addWidget(hint)
        bar=QProgressBar()
        bar.setTextVisible(False)
        bar.setRange(0,1000)
        bar.setFixedHeight(8)
        bar.setStyleSheet('QProgressBar{background:'+THEMES[self.theme_key].soft+';border-radius:4px;}'
                          'QProgressBar::chunk{background:'+THEMES[self.theme_key].accent+';border-radius:4px;}')
        focus.addWidget(bar)
        focus.addSpacing(12)

        def toggle():
            c=self.focus
            if not c.duration:
                c.start(monotonic(),mins.value(),tasks.currentData())
            elif c.last is None:
                c.last=monotonic()
            else:
                c.tick(monotonic())
                c.last=None
            self.show_focus()

        start=btn('开始专注',toggle,'main')
        stop=btn('结束并记录',self.finish_focus)
        rest=btn('休息 5 分钟',lambda:(self.focus.start(monotonic(),5,rest=True),self.show_focus()))
        row(focus,None,start,stop,rest,None)
        focus.addStretch()
        focus.addWidget(text('关闭面板后继续计时。休眠或计时中断超过 10 秒会暂停。专注按结束日入账，休息不计入统计，任务需手动勾选。'))

        def update(c,stamp,paused):
            active=bool(c.duration)
            clock.setText(stamp if active else f'{mins.value():02d}:00')
            hint.setText(('已暂停  ·  ' if paused and active else '')+c.hint[:66])
            start.setText(('继续' if paused else '暂停') if active else '开始专注')
            stop.setText('结束休息' if c.rest else '结束并记录')
            stop.setEnabled(active)
            for widget in (tasks,mins,rest):
                widget.setEnabled(not active)
            bar.setValue(int(1000*c.elapsed/c.duration) if active else 0)
            if getattr(d,'last_total',None)!=len(self.st.data.get('sessions',[])):
                render()

        chart=page(tabs,'学习统计')
        totals=text('','logo')
        chart.addWidget(totals)
        bars=[]
        for wd in '一二三四五六日':
            line=QProgressBar()
            line.setStyleSheet(bar.styleSheet())
            line.setTextVisible(False)
            line.setFixedHeight(10)
            value=text('')
            value.setMinimumWidth(106)
            row(chart,text('周'+wd),(line,1),value)
            bars.append((line,value))
        log=QListWidget()
        chart.addWidget(log,1)

        def render():
            data=self.st.data
            d.last_total=len(data.get('sessions',[]))
            s=stats(data,self.week)
            totals.setText(f"专注 {duration(s['total'])}    ·    任务 {s['done']}/{s['count']}    ·    阅读记录 {s['readings']} 条")
            for (line,value),sec in zip(bars,s['days']):
                line.setRange(0,max(60,max(s['days'])))
                line.setValue(sec)
                value.setText(duration(sec))
            log.clear()
            for record in reversed(s['sessions']):
                log.addItem(record['day']+'    '+duration(record['seconds'])+'    '+record['title'])
            if not s['sessions']:
                log.addItem('这一周还没有专注记录。')

        board(self,tabs,page)
        notebook(self,tabs,page)
        dashboard(self,tabs,page)
        backup=page(tabs,'备份与恢复')
        backup.addWidget(text('保存一份完整的本地数据','logo'))
        backup.addWidget(text('备份包含任务、专注、阅读、灵感、组会、草稿、课表和偏好设置。文件是未加密的 JSON，请妥善保管。不会复制插画、论文附件或 Windows 自启项。'))
        backup.addWidget(text('恢复前会检查格式并显示数量。确认后会先在数据目录保存一份恢复前快照，再整体替换数据。请先结束计时。'))

        def export():
            name,_=QFileDialog.getSaveFileName(d,'另存为新文件','原神周记-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'.json','JSON (*.json)',options=QFileDialog.DontConfirmOverwrite)
            if not name:
                return
            try:
                snapshot(self.st,Path(name))
            except FileExistsError:
                return QMessageBox.warning(d,'文件已存在','为保护旧备份，请使用新文件名。')
            except Exception as exc:
                return QMessageBox.warning(d,'备份失败',str(exc))
            QMessageBox.information(d,'已备份',name)

        def load():
            if self.focus.duration:
                return QMessageBox.information(d,'计时中','请先结束计时。')
            name,_=QFileDialog.getOpenFileName(d,'从备份恢复',str(self.st.folder),'JSON (*.json)')
            if not name:
                return
            try:
                data=read_backup(name)
                desc=f"备份有 {len(data['tasks'])} 项任务、{len(data['notes'])} 条阅读、{len(data.get('memos',[]))} 条灵感或组会记录和 {len(data.get('sessions',[]))} 次专注。确认替换当前全部数据？"
                if QMessageBox.question(d,'确认恢复',desc,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
                    return
                before=restore(self.st,data)
            except Exception as exc:
                return QMessageBox.warning(d,'恢复失败',str(exc))
            self.reload_preferences()
            QMessageBox.information(d,'已恢复','原数据已另存到 '+str(before))
            d.accept()
        row(backup,btn('导出备份',export,'main'),btn('从文件恢复',load),None)
        backup.addStretch()
        row(b,text('统计周  ·  '+weeklabel(self.week)),None,btn('关闭',d.accept))
        tabs.currentChanged.connect(lambda _:render())
        self.focus_ui=update
        mins.valueChanged.connect(self.show_focus)
        self.show_focus()
        try:
            d.exec_()
        finally:
            self.focus_ui=None
            d.deleteLater()

    def reload_preferences(self):
        cfg=self.st.data
        self.desk.placed=False
        self.motion_enabled=cfg.get('motion',True)
        key=cfg.get('theme','ganyu')
        self.apply_theme(key if key in THEMES else 'ganyu')
        self.refresh()
        self.update_quiet(datetime.now())
