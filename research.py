"""Paper board, local-only Zotero client and meeting/idea notebook."""
import json
import re
from datetime import date
from urllib.parse import urlencode
from uuid import uuid4

from PyQt5.QtCore import Qt, QUrl, QTimer
from PyQt5.QtGui import QDesktopServices
from http.client import HTTPConnection, HTTPException
from threading import Thread
from queue import Queue
from PyQt5.QtWidgets import (QLineEdit, QPlainTextEdit, QListWidget, QListWidgetItem,
    QHBoxLayout, QVBoxLayout, QDialog, QMessageBox, QComboBox)
from workbench import panel, text, btn, row, datebox
from planner import item, key, day


def lane(paper):
    if paper['decision']=='暂不跟进':
        return '暂不跟进'
    if paper['decision']=='补充查证':
        return '待核对'
    if paper['stage']=='已精读':
        return '已精读'
    if paper['decision']=='值得精读':
        return '待精读'
    return '待读' if paper['stage']=='待读' else '阅读中'


def transfer_action(data, memo, when, title):
    if not title.strip():
        raise ValueError('请先写下一项可执行的行动。')
    task=item(when,title)
    if any(key(t)==key(task) for t in data['tasks']):
        raise ValueError('当天已有同名任务。')
    task['memo_id']=memo['id']
    data['tasks'].append(task)
    return task


def zkey(k):
    if not isinstance(k,str) or not re.fullmatch('[A-Z0-9]{8}',k):
        raise ValueError('条目标识无效。')
    return k


def query(term=None,parent=None):
    if parent is not None:
        return 'items/'+zkey(parent)+'/children?itemType=attachment&limit=100'
    return 'items/top?'+urlencode(dict(q=term or '',qmode='titleCreatorYear',limit=40))


def unpack(rows, children):
    if not isinstance(rows,list):
        raise ValueError('本机接口返回了异常内容。')
    result=[]
    for entry in rows:
        data=entry['data']
        if children:
            if data.get('contentType')!='application/pdf':
                continue
            title=data.get('filename') or data.get('title') or 'PDF'
        else:
            if data.get('itemType') in ('note','attachment','annotation'):
                continue
            title=data.get('title')
            if not title:
                continue
        result.append(dict(title=str(title),zkey=zkey(entry['key']),
                           source=str(entry.get('meta',{}).get('creatorSummary','')),
                           doi=str(data.get('DOI','')),year=str(data.get('date',''))[:16]))
    return result


def linked(notes, incoming):
    for r in notes:
        if r.get('zkey')==incoming['zkey']:
            return r
    for r in notes:
        if r.get('doi') and r['doi'].casefold()==incoming['doi'].casefold():
            return r
        if not r.get('zkey') and ' '.join(r['title'].casefold().split())==' '.join(incoming['title'].casefold().split()):
            return r
    return None


def request_local(path):
    # Fixed loopback host. No system proxy, redirects, auth or file access.
    conn=HTTPConnection('127.0.0.1',23119,timeout=5)
    try:
        conn.request('GET','/api/users/0/'+path,headers={'Zotero-API-Version':'3'})
        reply=conn.getresponse()
        if reply.status!=200:
            return None
        return unpack(json.loads(reply.read(8*1024*1024)), '/children?' in path)
    except (OSError, HTTPException, TypeError,ValueError,KeyError,AttributeError):
        return None
    finally:
        conn.close()


def zotero(d, path, done):
    # The worker never touches Qt. Closing the dialog cancels delivery.
    out=Queue()
    poll=QTimer(d)
    def collect():
        if not out.empty():
            poll.stop()
            done(out.get_nowait())
            poll.timeout.disconnect(collect)
    poll.timeout.connect(collect)
    d.finished.connect(poll.stop)
    poll.start(60)
    Thread(target=lambda:out.put(request_local(path)),daemon=True).start()
    return poll


def launch(parent,k,pdf=False):
    cmd='open-pdf' if pdf else 'select'
    if not QDesktopServices.openUrl(QUrl(f'zotero://{cmd}/library/items/'+zkey(k))):
        QMessageBox.information(parent,'无法打开','请检查 Zotero 客户端和协议关联。')


def listing_entry(title, data):
    entry=QListWidgetItem(title)
    entry.setData(Qt.UserRole,data)
    entry.setToolTip(title)
    return entry


def zotero_browser(host, parent, paper=None):
    d,b=panel(parent,'打开 PDF' if paper else '从 Zotero 选择论文',700,510,
              '仅读取本机个人库。保存到周记时保留题名和条目标识，阅读状态由你填写。')
    term=QLineEdit()
    term.setPlaceholderText('题名、作者或年份，留空显示最近条目')
    result=QListWidget()
    result.setWordWrap(True)
    info=text('请保持 Zotero 正在运行，并允许本机 API 访问。')
    def receive(rows):
        search.setEnabled(True)
        if rows is None:
            info.setText('本机 Zotero 未响应，请打开客户端，在高级设置中允许本地 API 访问后重试。')
            return
        for data in rows:
            suffix=' · '.join(z for z in (data['source'],data['year']) if z)
            result.addItem(listing_entry(data['title']+('\n'+suffix if suffix else ''),data))
        result.setCurrentRow(0)
        pick.setEnabled(bool(rows))
        info.setText(f'显示 {len(rows)} 项' if rows else '未找到 PDF 附件。' if paper else '未找到匹配条目。')
    def run():
        if not search.isEnabled():
            return
        result.clear()
        search.setEnabled(False)
        pick.setEnabled(False)
        info.setText('正在读取本机 Zotero…')
        d.client=zotero(d,query(term.text().strip(),paper and paper['zkey']),receive)
    def choose():
        if not result.currentItem():
            return
        data=result.currentItem().data(Qt.UserRole)
        if paper:
            launch(d,data['zkey'],True)
        else:
            old=linked(host.st.data['notes'],data)
            if old:
                if QMessageBox.question(d,'已有记录','已找到相同条目，打开原记录并关联此 Zotero 条目？',
                        QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
                    return
            if not host.edit_reading(d,old,None,seed=data):
                return
        d.accept()
    search=btn('刷新' if paper else '检索',run)
    pick=btn('打开 PDF' if paper else '填写阅读记录',choose,'main')
    term.returnPressed.connect(run)
    if paper:
        term.setText(paper['title'])
        term.setReadOnly(True)
    row(b,(term,1),search)
    b.addWidget(result,1)
    row(b,(info,1),btn('关闭',d.reject),pick)
    result.itemDoubleClicked.connect(lambda _:choose())
    run()
    d.exec_()
    d.deleteLater()


def board(host, tabs, page):
    b=page(tabs,'科研看板')
    search=QLineEdit()
    search.setPlaceholderText('检索题名、方向或笔记')
    layout=QHBoxLayout()
    columns={}
    selected=[None]
    detail=text('选择论文查看记录')
    def choose(name):
        entry=columns[name].currentItem()
        if not entry:
            return
        selected[0]=entry.data(Qt.UserRole)
        for k,w in columns.items():
            if k!=name:
                w.clearSelection()
                w.setCurrentRow(-1)
        r=selected[0]
        detail.setText(f"{r['stage']} · {r['decision']}    {r['title'][:44]}"+('    ·    '+r['doi'] if r.get('doi') else ''))
        edit.setEnabled(True)
        for control in (pdf,locate):
            control.setEnabled(bool(r.get('zkey')))
    def refresh():
        selected[0]=None
        detail.setText('按阅读记录和本人判断分列，双击可编辑。')
        for control in (pdf,locate,edit):
            control.setEnabled(False)
        for w in columns.values():
            w.clear()
        for r in sorted(host.st.data['notes'],key=lambda r:r['day'],reverse=True):
            if search.text().casefold() not in ' '.join(map(str,r.values())).casefold():
                continue
            columns[lane(r)].addItem(listing_entry(r['title']+'\n'+r['field']+' · '+r['stage'],r))
        for name,w in columns.items():
            w.header.setText(name+'  '+str(w.count()))
    def edit_note(new=False):
        r=None if new else selected[0]
        if new or r:
            # Use the live record, not a QVariant copy.
            record=next((x for x in host.st.data['notes'] if r and r['id']==x['id']),None)
            host.edit_reading(tabs,record,None)
            refresh()
    def add():
        zotero_browser(host,tabs)
        refresh()
    row(b,(search,1),btn('＋ 阅读记录',lambda:edit_note(True)),btn('从 Zotero 选择',add,'main'))
    b.addLayout(layout,1)
    for name in ('待读','阅读中','待精读','待核对','已精读','暂不跟进'):
        column=QVBoxLayout()
        layout.addLayout(column,1)
        w=QListWidget()
        w.setWordWrap(True)
        w.setMinimumWidth(92)
        w.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        w.header=text(name,'required')
        column.addWidget(w.header)
        column.addWidget(w,1)
        columns[name]=w
        w.currentRowChanged.connect(lambda i,n=name:choose(n) if i>=0 else None)
        w.itemDoubleClicked.connect(lambda _:edit_note())
    locate=btn('定位条目',lambda:launch(tabs,selected[0]['zkey']))
    pdf=btn('打开 PDF',lambda:zotero_browser(host,tabs,selected[0]))
    edit=btn('编辑记录',edit_note,'main')
    b.addWidget(detail)
    row(b,None,locate,pdf,edit)
    search.textChanged.connect(refresh)
    refresh()


def notebook(host,tabs,page):
    b=page(tabs,'灵感与组会')
    mode=QComboBox()
    mode.addItems(['灵感库','组会记录'])
    search=QLineEdit()
    search.setPlaceholderText('按标题、关联论文或正文检索')
    notes=QListWidget()
    notes.setWordWrap(True)
    preview=QPlainTextEdit()
    preview.setReadOnly(True)
    def current():
        entry=notes.currentItem()
        return next((m for m in host.st.data.get('memos',[]) if entry and m['id']==entry.data(Qt.UserRole)),None)
    def draw():
        m=current()
        for button in (edit,action,remove):
            button.setEnabled(bool(m))
        if m:
            tasks=[t['day']+'  '+t['title'] for t in host.st.data['tasks'] if t.get('memo_id')==m['id']]
            extra='\n\n已加入计划\n'+'\n'.join(tasks) if tasks else ''
            preview.setPlainText(m['title']+'\n'+m.get('paper','')+'\n\n'+m['body']+extra)
        else:
            preview.setPlainText('可以记录一个具体问题、证据和待确认条件，或保存组会意见。')
    def refresh(uid=None):
        notes.clear()
        pick=0
        for m in sorted(host.st.data.get('memos',[]), key=lambda x:x['day'], reverse=True):
            if m['kind']==mode.currentText() and search.text().casefold() in ' '.join(map(str,m.values())).casefold():
                if m['id']==uid:
                    pick=notes.count()
                notes.addItem(listing_entry(m['day']+'\n'+m['title'],m['id']))
        notes.setCurrentRow(pick)
        draw()
    def write(new=False):
        m={} if new else current()
        if m is None:
            return
        dlg,v=panel(tabs,mode.currentText(),600,510)
        title=QLineEdit(m.get('title',''))
        title.setPlaceholderText('标题')
        v.addWidget(title)
        dt=datebox(day(m.get('day',str(date.today()))))
        ref=QComboBox()
        ref.setEditable(True)
        ref.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        ref.addItem('')
        ref.addItems(list(dict.fromkeys(r['title'] for r in host.st.data['notes'])))
        ref.setCurrentText(m.get('paper',''))
        ref.lineEdit().setPlaceholderText('可选，关联论文题名')
        row(v,dt,(ref,1))
        body=QPlainTextEdit(m.get('body',''))
        body.setPlaceholderText('导师意见、讨论结论、下一步行动' if mode.currentIndex() else '现有局限、改进想法、证据和待核条件')
        v.addWidget(body,1)
        def save():
            if not title.text().strip():
                title.setFocus()
                return
            memo=dict(id=m.get('id',uuid4().hex),title=title.text().strip(),kind=mode.currentText(),
                      day=str(dt.date().toPyDate()),paper=ref.currentText().strip(),body=body.toPlainText().strip())
            items=host.st.data.setdefault('memos',[])
            if m:
                items[items.index(m)]=memo
            else:
                items.append(memo)
            ok=host.save()
            dlg.done(int(ok))
            search.clear()
            refresh(memo['id'])
        row(v,None,btn('取消',dlg.reject),btn('保存',save,'main'))
        dlg.exec_()
        dlg.deleteLater()
    def convert():
        m=current()
        if not m:
            return
        dlg,v=panel(tabs,'加入周计划',520,270,'请确认具体行动和安排日期。原记录会保留。')
        inp=QLineEdit(preview.textCursor().selectedText().replace(chr(8233),' ') or m['title'])
        dt=datebox(date.today())
        v.addWidget(inp)
        v.addWidget(dt)
        def save():
            try:
                transfer_action(host.st.data,m,dt.date().toPyDate(),inp.text())
            except ValueError as exc:
                return QMessageBox.information(dlg,'未添加',str(exc))
            ok=host.save()
            dlg.done(int(ok))
            draw()
            host.refresh(True)
        row(v,None,btn('取消',dlg.reject),btn('确认添加',save,'main'))
        dlg.exec_()
        dlg.deleteLater()
    def delete():
        m=current()
        if m and QMessageBox.question(tabs,'确认删除','只删除此记录？已经加入的任务会保留。',
                QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
            host.st.data['memos'].remove(m)
            host.save()
            refresh()
    row(b,mode,(search,1),btn('＋ 新建',lambda:write(True),'main'))
    row(b,(notes,2),(preview,3))
    edit=btn('编辑',write)
    remove=btn('删除',delete,'danger')
    action=btn('加入计划',convert,'main')
    row(b,text('可先选中一段文字，再加入计划。'),None,remove,edit,action)
    search.textChanged.connect(lambda _:refresh())
    mode.currentIndexChanged.connect(lambda _:refresh())
    notes.currentRowChanged.connect(lambda _:draw())
    notes.itemDoubleClicked.connect(lambda _:write())
    refresh()
