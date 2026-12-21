"""Small non-blocking startup window."""
from PyQt6.QtCore import QPropertyAnimation, Qt
from PyQt6.QtWidgets import QLabel, QProgressBar, QVBoxLayout

from .. import __version__
from ..i18n import tr
from .theme import Landscape, make_icon, mono


class Splash(Landscape):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(410, 174)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 22, 25, 20)
        icon = QLabel()
        icon.setPixmap(make_icon("on").pixmap(38, 38))
        layout.addWidget(icon)
        layout.addWidget(QLabel("htb-tray", objectName="brand"))
        status = QLabel(f"v{__version__}  /  {tr('app.starting')}", objectName="muted")
        status.setFont(mono())
        layout.addWidget(status)
        layout.addStretch()
        bar = QProgressBar()
        bar.setTextVisible(False)
        bar.setFixedHeight(3)
        bar.setStyleSheet("background:#324558; selection-background-color:#a8f238; border:none;")
        layout.addWidget(bar)
        self.motion = QPropertyAnimation(bar, b"value", self)
        self.motion.setDuration(950)
        self.motion.setStartValue(0)
        self.motion.setEndValue(100)
        self.motion.finished.connect(self.close)
        self.move(self.screen().availableGeometry().center() - self.rect().center())

    def mousePressEvent(self, event):
        self.close()

    def showEvent(self, event):
        self.motion.start()
