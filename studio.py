"""Theme-aware weekly navigation, task checks and audio controls."""
from functools import lru_cache
from datetime import datetime

from PyQt5.QtCore import Qt, QRectF, QPointF, QSize
from PyQt5.QtGui import (QColor, QFont, QPainter, QPen, QPixmap)
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtWidgets import (QPushButton, QCheckBox, QWidget, QFrame, QLabel,
                             QVBoxLayout, QHBoxLayout, QDialog, QSlider)

from weekly import quiet_at

SYMBOLS = {
    'centre':'M12 5a8 8 0 1 0 .01 0M9 2h6M12 9v4l3 2M18 6l2-2',
    'week':'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2M7 3v4m10-4v4M3 10h18M8 15l3 3 5-5',
    'book':'M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1v14',
    'report':'M5 3h10l4 4v14H5ZM15 3v5h4M9 11h6m-6 4h6',
    'carry':'M4 18v-4q0-6 6-6h10m-5-5 5 5-5 5M9 19h10',
    'in':'M12 2v13m-5-5 5 5 5-5M3 15v4q0 2 2 2h14q2 0 2-2v-4',
    'out':'M12 15V2M7 7l5-5 5 5M3 15v4q0 2 2 2h14q2 0 2-2v-4',
    'folder':'M3 19V5h7l2 3h9v3M3 19l2-8h17l-2 8z',
    'alarm':'M5 10a7 7 0 0 1 14 0v4l2 3H3l2-3ZM10 20q2 2 4 0',
    'clock':'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v6l4 2',
    'art':'M12 3a9 9 0 1 0 0 18c4 0 0-6 4-6h2c6 0 4-12-6-12ZM7 12h.6M10 8h.6M15 8h.6M18 11h.6',
    'speaker':'M3 9h4l5-5v16l-5-5H3ZM16 8q4 4 0 8M19 5q7 7 0 14',
    'mute':'M3 9h4l5-5v16l-5-5H3ZM16 9l6 6m-6 0 6-6',
}


@lru_cache(maxsize=60)
def icon(name, color):
    path = SYMBOLS[name]
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
           f'<path fill="none" stroke="{color}" stroke-width="1.85" stroke-linecap="round" '
           f'stroke-linejoin="round" d="{path}"/></svg>')
    return svg_image(svg, 60)


def svg_image(svg,size):
    pix = QPixmap(size,size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    QSvgRenderer(svg.encode()).render(p)
    p.end()
    return pix


DUCK = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 72 72">
<circle cx="36" cy="36" r="35" fill="#fff3cd"/>
<ellipse cx="36" cy="56" rx="22" ry="4" fill="#ffc451"/>
<path d="M34 30 Q48 38 58 30 Q62 43 54 51 Q48 58 30 57 Q15 56 15 45 Q15 37 23 34Z" fill="#ffbd22"/>
<circle cx="29" cy="27" r="15" fill="#ffdb42"/>
<path d="M16 28 Q4 26 10 33 Q14 37 23 32Z" fill="#f47b27"/>
<circle cx="24" cy="24" r="2.4" fill="#573929"/>
<ellipse cx="30" cy="31" rx="4" ry="2.5" fill="#ff9963"/>
<path d="M30 43 Q30 36 39 39 Q48 43 52 38 Q49 51 35 50Q29 49 30 43" fill="#ffe66a"/>
<path d="M26 16Q30 14 34 16" stroke="white" stroke-width="3" stroke-linecap="round" fill="none"/>
</svg>"""


class RailButton(QPushButton):
    def __init__(self, host, title, symbol, handler):
        super().__init__(title)
        self.host = host
        self.symbol = symbol
        self.setToolTip(title)
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(lambda checked=False: handler())
        self.setSizePolicy(self.sizePolicy().Ignored,self.sizePolicy().Fixed)
        self.setObjectName('railButton')

    def sizeHint(self):
        return QSize(128,40)

    def paintEvent(self,event):
        t = self.host.banner.theme
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
        active = self.symbol=='week'
        box = QRectF(self.rect()).adjusted(1,1,-1,-1)
        p.setPen(Qt.NoPen)
        if self.isDown() or active or self.underMouse():
            p.setBrush(QColor(t.track if self.isDown() else t.soft))
            p.drawRoundedRect(box,10,10)
        if self.hasFocus() and not self.underMouse():
            p.setPen(QPen(QColor(t.glint),1))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(box,10,10)
        color = t.strong if active else t.ink
        compact=self.width()<85
        p.drawPixmap((self.width()-19)//2 if compact else 13,(self.height()-19)//2,19,19,icon(self.symbol,t.accent if active else t.muted))
        if compact:return
        f = QFont('Microsoft YaHei UI')
        f.setPixelSize(14)
        f.setBold(active)
        p.setFont(f)
        p.setPen(QColor(color))
        p.drawText(self.rect().adjusted(42,0,0,0),Qt.AlignLeft|Qt.AlignVCenter,self.text())


class Tick(QCheckBox):
    def __init__(self,host):
        super().__init__()
        self.host=host
        self.setFixedSize(24,24)

    def hitButton(self,pos):
        return self.rect().contains(pos)

    def paintEvent(self,event):
        t=self.host.banner.theme
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on=self.isChecked()
        p.setPen(QPen(QColor(t.accent if on or self.underMouse() or self.hasFocus() else t.glint),1.6))
        p.setBrush(QColor(t.accent if on else t.soft if self.underMouse() else '#ffffff'))
        p.drawEllipse(QPointF(12,12),9.3,9.3)
        if on:
            p.setPen(QPen(Qt.white,2.1,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
            p.drawLine(7,12,11,16)
            p.drawLine(11,16,17,9)


def rail(host, folder):
    frame=QFrame()
    frame.setObjectName('rail')
    layout=QVBoxLayout(frame)
    layout.setContentsMargins(11,18,11,12)
    layout.setSpacing(2)
    brand=QHBoxLayout()
    brand.setContentsMargins(9,0,0,4)
    brand.setSpacing(9)
    mark=QLabel()
    mark.setPixmap(host.windowIcon().pixmap(28,28))
    brand.addWidget(mark)
    title=QLabel('原神周记')
    title.setObjectName('logo')
    brand.addWidget(title,1)
    layout.addLayout(brand)
    host.nav=[]
    def group(title, items):
        label=QLabel(title)
        label.setObjectName('railTitle')
        layout.addWidget(label)
        for name,symbol,fn in items:
            bt=RailButton(host,name,symbol,fn)
            layout.addWidget(bt)
            host.nav.append(bt)
            if symbol=='clock':
                host.quiet_button=bt
            if symbol=='speaker':
                host.sound_button=bt
    group('我的一周',[
        ('周计划','week',lambda:host.jump(0)),('学习中心','centre',host.centre),('阅读记录','book',host.reading),
        ('周报汇总','report',host.report),('任务结转','carry',host.rollover)])
    group('计划文件',[
        ('导入计划','in',host.importer),('导出本周','out',host.output),
        ('打开数据目录','folder',folder)])
    layout.addStretch()
    group('个性设置',[
        ('角色主题','art',host.choose_theme),('提醒设置','alarm',host.settings),
        ('课表免打扰','clock',host.timetable),('点击音效','speaker',host.audio_settings)])
    return frame

