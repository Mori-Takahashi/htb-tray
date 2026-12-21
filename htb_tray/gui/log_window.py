"""OpenVPN log viewer."""
from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QPlainTextEdit, QVBoxLayout, QWidget

from ..core import VPN_LOG
from ..i18n import tr


class LogWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("log.title"))
        self.resize(800, 450)
        v = QVBoxLayout(self)
        self.t = QPlainTextEdit()
        self.t.setReadOnly(True)
        self.t.setFont(QFont("Monospace", 9))
        v.addWidget(self.t)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.reload)
        self.timer.start(1000)
        self._last = None

    def reload(self):
        if not self.isVisible():
            return
        try:
            data = VPN_LOG.read_bytes()[-65536:].decode(errors="replace")
        except OSError as ex:
            data = tr("log.none", err=ex)
        if data != self._last:
            self._last = data
            self.t.setPlainText(data)
            self.t.verticalScrollBar().setValue(self.t.verticalScrollBar().maximum())
