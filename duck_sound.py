"""Short local rubber-duck chirp. Never adjust the Windows mixer."""
import atexit
from array import array
from datetime import datetime
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from threading import Lock, Thread
import wave
import winsound

from PyQt5 import sip
from PyQt5.QtCore import QObject, Qt, QEvent, pyqtSignal
from PyQt5.QtWidgets import QApplication, QAbstractButton

from weekly import quiet_at

AUDIO = Path(__file__).with_name('小黄鸭.wav')


@lru_cache(maxsize=8)
def scaled_clip(volume):
    with wave.open(str(AUDIO), 'rb') as src:
        if src.getsampwidth() != 2 or src.getnframes() > 48000:
            raise ValueError("音效需要使用短时 16 位 PCM 格式")
        pcm = array('h', src.readframes(src.getnframes()))
        gain = min(100, max(0, volume)) / 100
        buffer = BytesIO()
        with wave.open(buffer, 'wb') as dst:
            dst.setparams(src.getparams())
            dst.writeframes(array('h', (round(v * gain) for v in pcm)).tobytes())
        return buffer.getvalue()


@atexit.register
def detach_audio():
    # --check, scripts and unit tests can exit without starting the Qt event loop.
    app = QApplication.instance()
    if app is not None and not sip.isdeleted(app):
        for top in app.topLevelWidgets():
            if isinstance(getattr(top, 'sound', None), DuckSound):
                if not sip.isdeleted(top.sound):
                    app.removeEventFilter(top.sound)


class DuckSound(QObject):
    error = pyqtSignal(str)

    def __init__(self, window):
        super().__init__(window)
        self.owner = window
        self.busy = Lock()
        self.failure = ''
        self.error.connect(self.record_error)
        app = QApplication.instance()
        app.installEventFilter(self)
        app.aboutToQuit.connect(self.detach)

    def detach(self):
        QApplication.instance().removeEventFilter(self)

    def record_error(self, message):
        self.failure = message
        self.owner.sound_button.setToolTip(message)

    def play(self, preview=None):
        config = self.owner.st.data
        if quiet_at(datetime.now(), config):
            return
        if preview is None and (not config.get('click_sound', True) or self.failure):
            return
        level = config.get('click_volume', 35) if preview is None else preview
        if not level or not self.busy.acquire(False):
            return
        if preview is not None:
            self.failure = ''
        def emit():
            try:
                winsound.PlaySound(scaled_clip(level), winsound.SND_MEMORY | winsound.SND_NODEFAULT)
            except (RuntimeError, OSError, ValueError, wave.Error, EOFError) as exc:
                self.error.emit('无法播放，请检查小黄鸭.wav 和音频设备。'+str(exc))
            finally:
                self.busy.release()
        Thread(target=emit, daemon=True).start()

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind not in (QEvent.MouseButtonRelease, QEvent.KeyPress):
            return False
        if not isinstance(obj, QAbstractButton) or not obj.isEnabled() or obj.property('noDuck'):
            return False
        # Walk through owned dialog windows as well as inline controls.
        parent = obj.parentWidget()
        while parent is not None and parent is not self.owner:
            parent = parent.parentWidget()
        if parent is None:
            return False
        if kind == QEvent.MouseButtonRelease:
            if event.button() != Qt.LeftButton or not obj.isDown() or not obj.rect().contains(event.pos()):
                return False
        elif event.isAutoRepeat() or event.key() not in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            return False
        self.play()
        return False

