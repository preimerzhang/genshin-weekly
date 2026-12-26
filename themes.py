"""Static planner themes. The same artwork is used in the gallery, banner and reminder."""
from functools import lru_cache
from dataclasses import dataclass
from pathlib import Path
from PyQt5.QtCore import Qt, QRect, QRectF, QPointF
from PyQt5.QtGui import (QColor, QFont, QLinearGradient, QPainter, QPainterPath,
                         QPen, QPixmap, QImageReader)
from PyQt5.QtWidgets import QPushButton, QScrollArea, QGridLayout, QWidget, QButtonGroup

ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Theme:
    name: str
    region: str
    caption: str
    accent: str
    strong: str
    ink: str
    muted: str
    base: str
    soft: str
    line: str
    track: str
    secondary: str
    secondary_bg: str
    glint: str


THEMES = {
    'ganyu': Theme('甘雨', '璃月', '云海清霜',
                   '#396eb8', '#245590', '#203f61', '#536e8d', '#f3f7fd',
                   '#e8f2ff', '#dce7f6', '#cfdef2', '#206a61', '#e3f6f0', '#82b9dd'),
    'furina': Theme('芙宁娜', '枫丹', '水色奏鸣',
                    '#4956ba', '#343e92', '#273667', '#55648b', '#f2f5ff',
                    '#e8ebff', '#dbe2fa', '#c8d4f4', '#136777', '#dff6fa', '#53bacd'),
    'yoimiya': Theme('宵宫', '稻妻', '夏夜花火',
                     '#be4827', '#942f18', '#59332d', '#8a5747', '#fff7ef',
                     '#ffeadc', '#f5dece', '#f6d2b9', '#825200', '#fff2c8', '#ffaf48'),
}



# Additional palettes derived from a main ink and highlight.
PORTRAITS = {
    'tsaritsa': ('至冬女皇', '至冬', '极夜霜冠', '#326893', '#203c67', '#8fc9ea', '#326b72'),
    'nahida': ('纳西妲', '须弥', '净善新芽', '#267458', '#214c3a', '#9ccc64', '#78611d'),
    'raiden': ('雷电将军', '稻妻', '鸣雷永恒', '#6943a2', '#3b295c', '#b395eb', '#485093'),
    'yae': ('八重神子', '稻妻', '神樱花信', '#ad4169', '#662940', '#eb91af', '#844438'),
    'ayaka': ('神里绫华', '稻妻', '白鹭庭雪', '#4469ae', '#293e6a', '#91b4ea', '#824672'),
    'hutao': ('胡桃', '璃月', '蝶引幽灯', '#aa393b', '#54252e', '#ec8253', '#845313'),
    'keqing': ('刻晴', '璃月', '玉衡夜色', '#8152a4', '#4c305d', '#c69de1', '#495e93'),
    'ningguang': ('凝光', '璃月', '琼台鎏金', '#93602b', '#513821', '#d6ac66', '#92473e'),
    'nilou': ('妮露', '须弥', '睡莲清歌', '#087381', '#164653', '#70c8cd', '#a44436'),
    'navia': ('娜维娅', '枫丹', '金蔷微光', '#92610d', '#453828', '#efba4d', '#365885'),
}

def tint(color, other, amount):
    a,b=QColor(color),QColor(other)
    return QColor(*(round(x*(1-amount)+y*amount)
                    for x,y in zip(a.getRgb()[:3],b.getRgb()[:3]))).name()

def portrait_theme(name, region, caption, accent, ink, glint, secondary):
    return Theme(name,region,caption,accent,tint(accent,ink,.42),ink,
                 tint(ink,'#727683',.54),tint('#ffffff',glint,.105),
                 tint('#ffffff',glint,.24),tint('#ffffff',accent,.17),
                 tint('#ffffff',glint,.46),secondary,tint('#ffffff',secondary,.113),glint)

THEMES.update({k:portrait_theme(*v) for k,v in PORTRAITS.items()})


ART_RATIO = 1.86


def read_fanart(key):
    # Optional user-provided images are never bundled or downloaded.
    for ext in ('png', 'jpg', 'jpeg'):
        path = ROOT / 'fanart' / (key + '.' + ext)
        if not path.is_file():
            continue
        reader = QImageReader(str(path))
        size = reader.size()
        if not size.isValid():
            continue
        w = min(size.width(), round(size.height() * ART_RATIO))
        h = round(w / ART_RATIO)
        if w < 2 or h < 1:
            continue
        reader.setClipRect(QRect((size.width()-w)//2, (size.height()-h)//2, w, h))
        image = reader.read()
        if not image.isNull():
            return QPixmap.fromImage(image.scaledToWidth(min(w,1180),Qt.SmoothTransformation))
    return QPixmap()


def landscape(theme):
    """Draw a theme-colored still landscape when no local artwork is available."""
    canvas = QPixmap(1116, 600)
    canvas.fill(QColor(theme.soft))
    p = QPainter(canvas)
    try:
        p.setRenderHint(QPainter.Antialiasing)
        sky = QLinearGradient(0, 0, 0, 470)
        sky.setColorAt(0, QColor(theme.strong))
        sky.setColorAt(.55, QColor(theme.glint))
        sky.setColorAt(1, QColor(theme.soft))
        p.fillRect(canvas.rect(), sky)
        p.setPen(Qt.NoPen)
        for radius, alpha in ((152, 24), (115, 46), (82, 245)):
            p.setBrush(QColor(255, 249, 220, alpha))
            p.drawEllipse(QPointF(754, 213), radius, radius)
        p.setBrush(QColor(255, 255, 255, 220))
        for x,y,r in [(86,122,5),(245,198,9),(318,94,4),(427,145,15),
                      (538,69,8),(595,206,5),(869,81,6),(958,164,13),(1039,68,4)]:
            star = QPainterPath(QPointF(x,y-r))
            for dx,dy in ((.22,-.22),(.75,0),(.22,.22),(0,1),(-.22,.22),(-.75,0),(-.22,-.22)):
                star.lineTo(x+dx*r,y+dy*r)
            p.drawPath(star)
        for color,alpha,points in [
            (theme.accent,105,[(-20,300),(167,374),(355,264),(562,376),(711,319),(827,372),(990,244),(1130,294)]),
            (theme.strong,165,[(-20,370),(213,257),(430,388),(506,362),(713,432),(870,384),(1130,316)]),
            (theme.ink,215,[(-20,395),(176,453),(312,397),(571,494),(846,448),(987,376),(1130,422)])]:
            ridge = QPainterPath(QPointF(0,600))
            for x,y in points:
                ridge.lineTo(x,y)
            ridge.lineTo(1116,600)
            ink = QColor(color)
            ink.setAlpha(alpha)
            p.fillPath(ridge,ink)
    finally:
        p.end()
    return canvas


@lru_cache(maxsize=len(THEMES))
def art(key):
    image = read_fanart(key)
    return landscape(THEMES[key]) if image.isNull() else image


def paint_art(painter,target,image,theme,portrait=False):
    """Keep the reading area clear and the face centered at every sidebar width."""
    painter.fillRect(target,QColor(theme.soft))
    if image.isNull():
        return
    w,h=target.width(),target.height()
    # All source-specific framing is handled once in read_fanart.
    width=w if portrait else min(w,h*ART_RATIO)
    x=w-width
    painter.save()
    painter.setClipRect(target,Qt.IntersectClip)
    if not portrait:
        image=image.scaledToWidth(round(width*painter.device().devicePixelRatioF()),Qt.SmoothTransformation)
    painter.drawPixmap(QRectF(target.x()+x,target.y(),width,h),image,QRectF(image.rect()))
    if not portrait:
        g=QLinearGradient(target.topLeft(),target.topRight())
        g.setColorAt(0,QColor(theme.soft))
        start=QColor(theme.base)
        mist=QColor(theme.base)
        mist.setAlpha(213)
        fade=QColor(theme.base)
        fade.setAlpha(0)
        a,b,c=.01,.14,.405
        g.setColorAt((x+a*width)/w,start)
        g.setColorAt((x+b*width)/w,mist)
        g.setColorAt((x+c*width)/w,fade)
        painter.fillRect(target,g)
    painter.restore()


class Gallery(QScrollArea):
    def __init__(self,selected,preview):
        super().__init__()
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setMinimumHeight(182)
        self.setMinimumWidth(414)
        page=QWidget()
        page.setObjectName('items')
        self.grid=QGridLayout(page)
        self.grid.setContentsMargins(0,0,6,2)
        self.grid.setSpacing(10)
        self.grid.setAlignment(Qt.AlignTop|Qt.AlignHCenter)
        self.setWidget(page)
        self.group=QButtonGroup(self)
        self.cards=[]
        self.region='全部'
        self.columns=0
        for key,t in THEMES.items():
            card=ThemeCard(key)
            self.cards.append(card)
            self.group.addButton(card)
            card.setChecked(key==selected)
            card.clicked.connect(lambda checked,k=key:preview(k))
        self.arrange()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'cards'):
            self.arrange()

    def arrange(self,region=None):
        cols=max(2,min(5,(self.width()-6)//194))
        if region is None and cols==self.columns:
            return
        self.columns=cols
        if region is not None:
            self.region=region
            self.verticalScrollBar().setValue(0)
        while self.grid.count():
            self.grid.takeAt(0)
        i=0
        for card in self.cards:
            shown=self.region in ('全部',card.theme.region)
            if shown:
                self.grid.addWidget(card,i//cols,i%cols)
                i+=1
            card.setVisible(shown)

    def reveal(self):
        card=self.group.checkedButton()
        if card and card.isVisible():
            self.ensureWidgetVisible(card,0,5)


class ThemeCard(QPushButton):
    def __init__(self, key):
        super().__init__()
        self.theme = THEMES[key]
        self.setObjectName(key)
        self.setCheckable(True)
        self.setAutoDefault(False)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(self.theme.name + ' · ' + self.theme.caption)
        self.setFixedSize(184, 158)
        image=art(key)
        # Downsample once at screen resolution, not on every hover.
        size=round(97*self.devicePixelRatioF())
        self.thumbnail=image.scaledToHeight(size,Qt.SmoothTransformation) if not image.isNull() else image
        self.setToolTip(f'{self.theme.name} · 自选插画可放在 fanart/{key}.png，重启后生效')

    def paintEvent(self, event):
        t = self.theme
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        frame = QPainterPath()
        frame.addRoundedRect(QRectF(2, 2, 180, 154), 15, 15)
        p.fillPath(frame, QColor('white'))
        p.setClipPath(frame)
        paint_art(p, QRectF(2, 2, 180, 97), self.thumbnail, t, True)
        p.setClipping(False)
        selected = self.isChecked()
        color = t.accent if selected or self.hasFocus() else t.glint if self.underMouse() else t.line
        p.setPen(QPen(QColor(color), 3 if selected else 1.5))
        p.drawPath(frame)
        font = QFont('Microsoft YaHei UI')
        font.setPixelSize(18)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor(t.ink))
        p.drawText(13, 122, t.name)
        font.setPixelSize(13)
        font.setBold(False)
        p.setFont(font)
        p.setPen(QColor(t.muted))
        p.drawText(13, 144, t.region + '  ·  ' + t.caption)
        p.setPen(Qt.NoPen)
        for i, c in enumerate((t.accent, t.glint, t.track)):
            p.setBrush(QColor(c))
            p.drawEllipse(QPointF(134 + i*14, 116), 5, 5)
        if selected:
            p.setBrush(QColor(t.accent))
            p.setPen(QPen(Qt.white, 2))
            p.drawEllipse(QPointF(160, 23), 12, 12)
            p.drawLine(154, 23, 158, 27)
            p.drawLine(158, 27, 166, 19)
