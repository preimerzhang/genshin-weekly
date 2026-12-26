"""Dialogs for weekly planning. No network access or modifications to original documents."""
from datetime import date, datetime, timedelta
from uuid import uuid4
from copy import deepcopy
from pathlib import Path

from PyQt5.QtCore import Qt, QDate, QTime
from PyQt5.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDateEdit, QDialog, QFileDialog, QFrame,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
    QPlainTextEdit, QPushButton, QScrollArea, QTimeEdit, QVBoxLayout, QWidget
)
from planner import BASE, day, mon
from weekly import (FIELDS, STAGES, DECISIONS, WD, entries, transfers, state,
                    carry, undo_carry, reading_text, summary, quiet_at)


def text(value, style='hint'):
    w = QLabel(str(value))
    w.setTextFormat(Qt.PlainText)
    w.setWordWrap(True)
    w.setObjectName(style)
    return w


def btn(title, fn, style=''):
    b = QPushButton(title)
    b.setObjectName(style)
    b.setAutoDefault(False)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda _=False: fn())
    return b


def row(layout, *items):
    h = QHBoxLayout()
    h.setSpacing(9)
    for w in items:
        if w is None:
            h.addStretch()
        elif isinstance(w, tuple):
            h.addWidget(*w)
        else:
            if isinstance(w,QLabel):
                w.setWordWrap(False)
            h.addWidget(w)
    layout.addLayout(h)
    return h


def panel(parent, title, width, height, hint=''):
    d = QDialog(parent)
    d.setWindowTitle(title)
    size = QApplication.primaryScreen().availableGeometry()
    d.resize(min(width, size.width()-32), min(height, size.height()-65))
    b = QVBoxLayout(d)
    b.setContentsMargins(21, 19, 21, 19)
    b.setSpacing(12)
    b.addWidget(text(title,'big'))
    if hint:
        b.addWidget(text(hint))
    return d, b


def scroll(layout):
    a = QScrollArea()
    a.setWidgetResizable(True)
    a.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    layout.addWidget(a, 1)
    return a


def combo(values, current=None):
    w = QComboBox()
    w.addItems(values)
    if current is not None:
        w.setCurrentText(current)
    w.setFocusPolicy(Qt.StrongFocus)
    return w


def datebox(value):
    w = QDateEdit(QDate(value.year, value.month, value.day))
    w.setCalendarPopup(True)
    w.setDisplayFormat('yyyy-MM-dd ddd')
    return w


def weeklabel(w):
    return f"{w}  —  {w+timedelta(6)}"


def plain_list(content):
    w = QListWidget()
    w.setWordWrap(True)
    w.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    w.setSpacing(1)
    w.setStyleSheet('QListWidget {selection-color: palette(text); selection-background-color: palette(alternate-base);}')
    content.addWidget(w, 1)
    return w


def export_text(d, filename, body):
    dest, _ = QFileDialog.getSaveFileName(d,'另存为 Markdown',str(BASE.parent/filename),'Markdown (*.md)')
    if not dest:
        return
    try:
        dest = Path(dest)
        if dest.suffix.lower() != '.md':
            dest = Path(str(dest)+'.md')
        with dest.open('x', encoding='utf-8') as f:
            f.write(body)
    except FileExistsError:
        QMessageBox.information(d,'保留原文件','这个文件已经存在，请换个名称另存。')
    except OSError as exc:
        QMessageBox.warning(d,'导出失败',str(exc))


class Workspace:
    def apply_rollover(self, parent, week, actions, reversals):
        data = self.st.data
        tasks, notes = data['tasks'], data['notes']
        try:
            if reversals:
                tasks, notes = undo_carry(tasks, notes, reversals)
            if actions:
                tasks = carry(tasks, actions, week)
        except ValueError as exc:
            QMessageBox.warning(parent,'还没有保存',str(exc))
            return False
        if reversals:
            originals = {t['id']: t for t in data['tasks']}
            changes = []
            for uid, child in reversals.items():
                old, new = originals[uid], originals[child]
                status = new.get('origin_state', '待办')
                changes.append(f"{new['day']} → {old['day']}  ·  {status}\n"
                               f"【{new['kind']}】{new['title']}")
                if new['title'] != old['title'] or new['kind'] != old['kind']:
                    changes.append(f"将替换原内容【{old['kind']}】{old['title']}")
                if new.get('disposition'):
                    changes.append(f"移除目标周的「{new['disposition']}」状态")
            dlg, layout = panel(parent, '撤回结转', 510, min(510, 270+58*len(changes)),
                                '任务回到原日期，移除目标周副本。保留最新标题、类型和关联阅读记录。')
            preview = QPlainTextEdit()
            preview.setReadOnly(True)
            preview.setPlainText('\n'.join(changes))
            layout.addWidget(preview, 1)
            count = f'撤回 {len(reversals)} 项'
            if actions:
                count += f'，同时处理另外 {len(actions)} 项'
            cancel = btn('取消',dlg.reject)
            cancel.setDefault(True)
            row(layout,text(count),None,cancel,btn('确认撤回',dlg.accept,'main'))
            accepted = dlg.exec_() == QDialog.Accepted
            dlg.deleteLater()
            if not accepted:
                return False
        data.update(tasks=tasks, notes=notes)
        saved = self.save()
        self.refresh(True)
        return saved

    def recall(self, uid, child):
        self.apply_rollover(self, self.week, {}, {uid: child})

    def rollover(self):
        d,b = panel(self,'未完成任务结转',760,540,
                    '结转会在目标周生成新待办。选中原周的「撤回结转」可一次撤回多项，连续结转请从最后一次开始。')
        source = combo(['所选周   '+weeklabel(self.week),'前一周   '+weeklabel(self.week-timedelta(7))])
        b.addWidget(source)
        area = scroll(b)
        fields = {}
        note = text('')
        def changed():
            total = sum(a.currentIndex()!=0 for a,_ in fields.values())
            note.setText(f'共 {len(fields)} 项可处理，已选择 {total} 项')
            ok.setEnabled(total>0)
            source.setEnabled(not total)
        def reload_rows():
            w = self.week - timedelta(days=7*source.currentIndex())
            tasks = self.st.data['tasks']
            moved = transfers(tasks)
            fields.clear()
            pane = QWidget()
            pane.setObjectName('items')
            box = QVBoxLayout(pane)
            box.setContentsMargins(1,1,5,1)
            box.setSpacing(8)
            for t in entries(tasks,w):
                if t['done']:
                    continue
                card = QFrame()
                card.setObjectName('row')
                v = QVBoxLayout(card)
                v.setContentsMargins(14,11,14,11)
                v.addWidget(text(t['title'],''))
                tag = text(t['day'][5:]+'  ·  '+t['kind']+'  ·  '+(state(t,moved) or '待办'))
                tag.setWordWrap(False)
                if t['id'] in moved:
                    child = moved[t['id']]
                    action = combo(['保留原状','撤回结转'])
                    action.currentIndexChanged.connect(changed)
                    fields[t['id']] = action, child['id']
                    row(v,tag,None,action)
                else:
                    options = ['保留原状','结转','暂缓','已取消']
                    if t.get('disposition'):
                        options.remove(t['disposition'])
                        options.append('恢复待办')
                    action = combo(options)
                    action.setItemText(action.findText('结转'),'结转到')
                    idx = action.findText('已取消')
                    if idx>=0:
                        action.setItemText(idx,'取消任务')
                    when = datebox(day(t['day']) + timedelta(7))
                    when.setMinimumDate(QDate.fromString(str(w+timedelta(7)),'yyyy-MM-dd'))
                    when.setEnabled(False)
                    fields[t['id']] = action,when
                    action.currentTextChanged.connect(lambda name,when=when:when.setEnabled(name=='结转到'))
                    action.currentIndexChanged.connect(changed)
                    row(v,tag,None,action,when)
                box.addWidget(card)
            if not box.count():
                box.addWidget(text('这周没有未完成的任务。可以切换到前一周查看。'))
            box.addStretch()
            area.setWidget(pane)
            changed()
        def submit():
            w = self.week - timedelta(days=7*source.currentIndex())
            actions = {}
            reversals = {}
            for uid,(cb,dt) in fields.items():
                if cb.currentIndex():
                    name = cb.currentText()
                    if name == '撤回结转':
                        reversals[uid] = dt
                        continue
                    actions[uid] = ({'取消任务':'已取消','结转到':'结转'}.get(name,name),dt.date().toPyDate())
            if self.apply_rollover(d,w,actions,reversals):
                d.accept()
        ok = btn('确认处理',submit,'main')
        row(b,note,None,btn('关闭',d.reject),ok)
        source.currentIndexChanged.connect(reload_rows)
        reload_rows()
        d.exec_()
        d.deleteLater()

    def reading(self, task=None):
        d,b = panel(self,'科研阅读记录',730,530,weeklabel(self.week)+'   ·   阅读进度单独记录，关联任务不会改变勾选状态。')
        search = QLineEdit()
        search.setPlaceholderText('检索论文、方向、方法或思考')
        all_weeks = QCheckBox('全部周次')
        row(b,(search,1),all_weeks,btn('＋  记一篇',lambda:edit(True),'main'))
        listing = plain_list(b)
        stats = text('')
        def records():
            notes = self.st.data['notes']
            pool = notes if all_weeks.isChecked() else entries(notes,self.week)
            term = search.text().strip().casefold()
            return sorted([r for r in pool if term in ' '.join(str(v) for v in r.values()).casefold()],
                          key=lambda r:r['day'],reverse=True)
        def reload_list():
            listing.clear()
            for r in records():
                line = f"{r['day']}    {r['field']}   ·   {r['stage']}   ·   {r['decision']}\n{r['title']}"
                entry = QListWidgetItem(line)
                entry.setData(Qt.UserRole,r['id'])
                entry.setToolTip(r.get('thought') or r.get('problem') or '双击查看和编辑')
                listing.addItem(entry)
            listing.setCurrentRow(0)
            n = listing.count()
            stats.setText(f'{n} 条记录' if n else '暂无记录，点「记一篇」开始。')
            for button in (change,remove,download):
                button.setEnabled(n>0)
        def selected():
            if listing.currentItem():
                uid = listing.currentItem().data(Qt.UserRole)
                return next((r for r in self.st.data['notes'] if r['id']==uid),None)
        def edit(create=False):
            record = None if create else selected()
            if not create and not record:
                return
            if self.edit_reading(d,record,task if create else None):
                search.clear()
                if mon(day(self.last_note_day))!=self.week:
                    all_weeks.setChecked(True)
                reload_list()
        def delete():
            r = selected()
            if r and QMessageBox.question(d,'删除阅读记录','删除《'+r['title']+'》的这条记录？关联任务将保留。',
                    QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
                self.st.data['notes'].remove(r)
                self.save()
                reload_list()
        change = btn('查看 / 编辑',edit)
        remove = btn('删除',delete,'danger')
        download = btn('导出列表',lambda:export_text(d,'阅读记录-'+str(self.week)+'.md',reading_text(records())))
        row(b,stats,None,remove,download,change,btn('完成',d.accept,'main'))
        search.textChanged.connect(reload_list)
        all_weeks.toggled.connect(reload_list)
        listing.itemDoubleClicked.connect(lambda _:edit())
        reload_list()
        if task:
            all_weeks.setChecked(True)
            linked = [r for r in records() if r.get('task')==task['id']]
            if linked:
                search.setText(linked[0]['title'])
            else:
                edit(True)
        d.exec_()
        d.deleteLater()

    def edit_reading(self,parent,record,task,seed=None):
        d,b = panel(parent,'编辑阅读记录' if record else '新增阅读记录',710,725,
                    '只需填写题名。阅读进度请按实际情况选择，自己的思考会同步到周报草稿。')
        r = {**(seed or {}), **(record or {})}
        if seed:
            r.update({k:seed[k] for k in ('zkey','doi','source','year') if seed.get(k)})
        title = QLineEdit(r.get('title',''))
        title.setPlaceholderText('论文题名或简称')
        title.setClearButtonEnabled(True)
        b.addWidget(title)
        initial = self.today if mon(self.today)==self.week else self.week
        dt = datebox(day(r.get('day',str(initial))))
        field = combo(['方向 B','方向 C','TTS 方法','其他'],r.get('field','方向 C'))
        stage = combo(STAGES,r.get('stage'))
        decision = combo(DECISIONS,r.get('decision'))
        row(b,(dt,1),(field,1),(stage,1),(decision,1))
        ref = QComboBox()
        ref.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        ref.setMinimumContentsLength(10)
        ref.addItem('不关联任务',None)
        chosen = r.get('task') or (task and task['id'])
        for t in self.st.data['tasks']:
            if t['id']==chosen or mon(day(t['day']))==mon(dt.date().toPyDate()):
                ref.addItem(t['day']+'  '+t['title'],t['id'])
        if chosen and ref.findData(chosen)<0:
            ref.addItem('原任务已删除',chosen)
        ref.setCurrentIndex(max(0,ref.findData(chosen)))
        row(b,text('关联任务'),(ref,1))
        area = scroll(b)
        pane = QWidget()
        pane.setObjectName('items')
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(1,0,5,0)
        layout.setSpacing(7)
        editors = {}
        hints = ('谁在什么条件下遇到了什么困难？','作者改变了哪一步？',
                 '记录图表编号、指标、对照和实验条件','作者指出了哪些局限？还缺哪些资源？',
                 '哪里可以增加候选、验证或推理预算？','记录自己的理解、疑问或取舍，和作者结论分开写。')
        for (key,label),hint in zip(FIELDS,hints):
            layout.addWidget(text(label,''))
            ed = QPlainTextEdit()
            ed.setFixedHeight(95 if key=='thought' else 70)
            ed.setPlaceholderText(hint)
            ed.setPlainText(r.get(key,''))
            layout.addWidget(ed)
            editors[key] = ed
        area.setWidget(pane)
        def commit():
            if not title.text().strip():
                title.setFocus()
                return QMessageBox.information(d,'还缺题名','请先填入论文题名或简称。')
            new = dict(r,id=r.get('id',uuid4().hex),day=str(dt.date().toPyDate()),
                       title=title.text().strip(),field=field.currentText(),stage=stage.currentText(),
                       decision=decision.currentText(),task=ref.currentData())
            new.update({key:ed.toPlainText().strip() for key,ed in editors.items()})
            notes = self.st.data['notes']
            if record:
                notes[notes.index(record)] = new
            else:
                notes.append(new)
            if self.save():
                self.last_note_day = new['day']
                d.accept()
        row(b,text('待读条目不计入本周阅读。'),None,btn('取消',d.reject),btn('保存记录',commit,'main'))
        accepted = d.exec_()==QDialog.Accepted
        d.deleteLater()
        return accepted

    def report(self):
        d,b = panel(self,'周报自动汇总',762,690,
                    weeklabel(self.week)+'   ·   按已完成任务、实际阅读记录和下周待办自动整理。草稿仅保存在本机。')
        uid = str(self.week)
        data = self.st.data
        fresh = summary(data,self.week)
        old = data['drafts'].get(uid)
        saved = [(old or {}).get('body',fresh)]
        notes = entries(data['notes'],self.week)
        tasks = entries(data['tasks'],self.week)
        row(b,text('完成任务  '+str(sum(t['done'] for t in tasks)),'required'),
            text('阅读记录  '+str(sum(r['stage']!='待读' for r in notes)),'extra'),
            None,btn('查看最新汇总',lambda:review(),'small'))
        hint = text('自动汇总已更新，当前显示你保存的草稿。可先查看最新汇总再决定是否替换。'
                    if old and old['source']!=fresh else
                    '正在编辑本地草稿。' if old else '以下内容可编辑。未填写的个人思考会保留提示。')
        b.addWidget(hint)
        body = QPlainTextEdit()
        body.setPlainText(saved[0])
        body.setStyleSheet('font-size:15px;padding:14px;')
        b.addWidget(body,1)
        def review():
            dlg,v = panel(d,'最新汇总',690,580,'根据目前的记录重新生成。保留草稿可返回继续编辑。')
            preview = QPlainTextEdit()
            preview.setPlainText(fresh)
            preview.setReadOnly(True)
            v.addWidget(preview,1)
            row(v,None,btn('保留草稿',dlg.reject),btn('用汇总替换编辑区',dlg.accept,'main'))
            if dlg.exec_()==QDialog.Accepted:
                body.setPlainText(fresh)
                hint.setText('已加载最新汇总，保存草稿后才会替换本机旧稿。')
            dlg.deleteLater()
        def copy():
            QApplication.clipboard().setText(body.toPlainText())
            hint.setText('已复制当前内容。')
        def save():
            value = body.toPlainText()
            if not value.strip():
                QMessageBox.information(d,'空草稿','请填写内容，或从最新汇总恢复。')
                return False
            drafts = self.st.data['drafts']
            if value==fresh:
                drafts.pop(uid,None)
            else:
                drafts[uid] = {'body':value,'source':fresh}
            if self.save():
                saved[0] = value
                hint.setText('已保存。重新打开时自动汇总最新进度。' if value==fresh else '已保存个人草稿，新的记录不会覆盖它。')
                return True
            return False
        row(b,btn('复制全文',copy),btn('另存 Markdown',lambda:export_text(d,'周报草稿-'+uid+'.md',body.toPlainText())),
            None,btn('关闭',d.reject),btn('保存草稿',save,'main'))
        while True:
            d.exec_()
            if body.toPlainText()==saved[0]:
                break
            reply = QMessageBox.question(self,'周报尚未保存','保存刚才修改的草稿吗？',
                QMessageBox.Save|QMessageBox.Discard|QMessageBox.Cancel,QMessageBox.Save)
            if reply==QMessageBox.Discard or (reply==QMessageBox.Save and save()):
                break
        d.deleteLater()

    def timetable(self):
        d,b = panel(self,'课表免打扰',690,510,
                    '按电脑本地时间生效。上课或开会期间暂停弹窗，结束后在提醒时间内最多补一次。')
        cfg = self.st.data
        staged = deepcopy(cfg['courses'])
        enabled = QCheckBox('启用课表免打扰')
        enabled.setChecked(cfg['silence'])
        row(b,enabled,None,btn('＋  添加时段',lambda:edit(True),'main'))
        info = text('')
        b.addWidget(info)
        listing = plain_list(b)
        def selected():
            entry = listing.currentItem()
            if entry:
                return next((r for r in staged if r['id']==entry.data(Qt.UserRole)),None)
        def render():
            listing.clear()
            staged.sort(key=lambda r:(r['weekday'],r['start'],r['first']))
            for r in staged:
                repeat = '每周'+WD[r['weekday']] if r['first']!=r['last'] else '周'+WD[r['weekday']]
                span = r['first']+'  至  '+r['last'] if r['first']!=r['last'] else r['first']+'  ·  仅一次'
                if r['last']<str(date.today()):
                    span += '  ·  已结束'
                entry = QListWidgetItem(f"{repeat}    {r['start']} – {r['end']}     {r['title']}\n{span}")
                entry.setData(Qt.UserRole,r['id'])
                listing.addItem(entry)
            listing.setCurrentRow(0)
            for button in (remove,change):
                button.setEnabled(bool(staged))
            live = quiet_at(datetime.now(),dict(courses=staged,silence=enabled.isChecked()))
            info.setText('当前静音中  ·  '+'、'.join(x['title'] for x in live) if live else
                         ('已安排 '+str(len(staged))+' 个时段，当前不在静音时间。' if staged else '暂无时段。可添加每周课程或单次会议。') if enabled.isChecked() else
                         '免打扰已关闭，现有时段将保留。')
        def edit(create=False):
            curr = None if create else selected()
            if not create and not curr:
                return
            r = curr or {}
            form,v = panel(d,'设置时段',510,350,'选择第一次上课或开会的日期。每周重复时沿用这一天的星期。')
            title = QLineEdit(r.get('title',''))
            title.setPlaceholderText('课程或会议名称，例如 数理统计')
            v.addWidget(title)
            start = QTimeEdit(QTime.fromString(r.get('start','08:30'),'HH:mm'))
            end = QTimeEdit(QTime.fromString(r.get('end','11:50'),'HH:mm'))
            for clock in (start,end):
                clock.setDisplayFormat('HH:mm')
            row(v,text('开始'),(start,1),text('结束'),(end,1))
            first = datebox(day(r.get('first',str(date.today()))))
            last = datebox(day(r.get('last',str(date.today()+timedelta(7*15)))))
            repeat = QCheckBox('每周重复')
            repeat.setChecked(r.get('first')!=r.get('last'))
            def update_end():
                last.setEnabled(repeat.isChecked())
                last.setMinimumDate(first.date())
                if repeat.isChecked() and last.date()==first.date():
                    last.setDate(first.date().addDays(7))
            repeat.toggled.connect(update_end)
            first.dateChanged.connect(update_end)
            update_end()
            row(v,text('首次日期'),(first,1),repeat)
            row(v,text('重复至'),(last,1))
            def add():
                if not title.text().strip():
                    return QMessageBox.warning(form,'缺少名称','请填写课程或会议名称。')
                if start.time()>=end.time():
                    return QMessageBox.warning(form,'请调整时间','结束时间须晚于开始时间，且两者在同一天。')
                since = first.date().toPyDate()
                val = dict(id=r.get('id',uuid4().hex),title=title.text().strip(),
                           weekday=since.weekday(),first=str(since),
                           last=str(last.date().toPyDate() if repeat.isChecked() else since),
                           start=start.time().toString('HH:mm'),end=end.time().toString('HH:mm'))
                if any(other['id']!=val['id'] and all(other[k]==val[k] for k in val if k!='id') for other in staged):
                    return QMessageBox.information(form,'时段已存在','列表中已包含完全相同的时段。')
                if curr:
                    staged[staged.index(curr)] = val
                else:
                    staged.append(val)
                form.accept()
                render()
            row(v,None,btn('取消',form.reject),btn('加入列表',add,'main'))
            form.exec_()
            form.deleteLater()
        def delete():
            r = selected()
            if r:
                staged.remove(r)
                render()
        def commit():
            self.st.data.update(courses=staged,silence=enabled.isChecked())
            if self.save():
                d.accept()
                self.refresh(True)
                self.update_quiet(datetime.now())
        remove = btn('移除时段',delete,'danger')
        change = btn('编辑时段',edit)
        enabled.toggled.connect(render)
        listing.itemDoubleClicked.connect(lambda _:edit())
        row(b,remove,change,None,btn('取消',d.reject),btn('保存课表',commit,'main'))
        render()
        d.exec_()
        d.deleteLater()

    def update_quiet(self,now):
        live = quiet_at(now,self.st.data)
        self.quiet_button.setText('静音中' if live else '课表免打扰')
        self.quiet_button.setToolTip('、'.join(r['title'] for r in live) if live else '设置课程与会议的静音时间')
        if live and self.popup and self.popup.isVisible():
            self.popup.close()
        return bool(live)

