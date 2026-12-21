"""Shared colors, controls and artwork for the tray and desktop windows."""
import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor,
    QFontDatabase,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import QApplication, QLabel, QWidget

HTB_GREEN = "#a8f238"
MUTED = "#9caec2"


def mono():
    return QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)


def apply(app: QApplication) -> None:
    app.setStyle("Fusion")
    pal = QPalette()
    for role, col in [(QPalette.ColorRole.Window, "#0b111b"), (QPalette.ColorRole.WindowText, "#ecf2fa"),
                      (QPalette.ColorRole.Base, "#101926"), (QPalette.ColorRole.AlternateBase, "#131e2d"),
                      (QPalette.ColorRole.Text, "#ecf2fa"), (QPalette.ColorRole.Button, "#192637"),
                      (QPalette.ColorRole.ButtonText, "#ecf2fa"), (QPalette.ColorRole.Highlight, "#2a553f"),
                      (QPalette.ColorRole.HighlightedText, "#ffffff"),
                      (QPalette.ColorRole.ToolTipBase, "#192637"),
                      (QPalette.ColorRole.ToolTipText, "#ecf2fa"),
                      (QPalette.ColorRole.PlaceholderText, MUTED)]:
        pal.setColor(role, QColor(col))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText, QPalette.ColorRole.WindowText):
        pal.setColor(QPalette.ColorGroup.Disabled, role, QColor("#76869c"))
    app.setPalette(pal)
    app.setStyleSheet("""
        QLabel#brand { font-size: 21px; font-weight: bold; }
        QLabel#section { font-size: 18px; font-weight: bold; }
        QLabel#muted { color: #9caec2; }
        QLabel#tag { color: #a8f238; background: #1d3024; padding: 3px 7px; border-radius: 5px; }
        QPushButton, QLineEdit, QComboBox, QSpinBox {
            background: #172334; padding: 7px 12px; border: 1px solid #304157; border-radius: 6px;
        }
        QLineEdit, QSpinBox { background: #101926; padding: 8px; }
        QSpinBox { padding-right: 22px; }
        QPushButton:hover, QPushButton:focus, QComboBox:focus, QSpinBox:focus, QLineEdit:focus {
            border-color: #a8f238;
        }
        QPushButton:pressed { background: #243f38; }
        QPushButton#primary, QPushButton:checked {
            background: #a8f238; color: #101820; font-weight: bold; border-color: #a8f238;
        }
        QPushButton#primary:hover, QPushButton#primary:focus { background: #c1ff68; }
        QPushButton#danger:enabled { color: #ff9396; }
        QPushButton:disabled { background: #121b28; color: #78899e; border-color: #243143; }
        QTableWidget, QPlainTextEdit {
            border: 1px solid #253448; border-radius: 7px; gridline-color: #253448;
        }
        QTableWidget::item { padding: 4px 8px; }
        QTableWidget::item:hover:!selected { background: #1d2b3d; }
        QTableWidget QLineEdit { padding: 1px; border-radius: 2px; }
        QHeaderView::section {
            background: #192637; color: #b7c8da; font-weight: bold; padding: 8px; border: none;
        }
        QTabWidget::pane { border: 1px solid #253448; border-radius: 6px; background: #101926; }
        QTabBar::tab { background: #0b111b; padding: 9px 14px; color: #b7c8da; }
        QTabBar::tab:selected { color: #a8f238; border-bottom: 2px solid #a8f238; }
        QMenu { padding: 5px; border: 1px solid #304157; background: #101926; }
        QMenu::item { padding: 6px 26px 6px 12px; border-radius: 4px; }
        QMenu::item:selected { background: #264537; color: #c1ff68; }
        QMenu::separator { height: 1px; background: #29384a; margin: 4px 8px; }
        QToolTip { color: #ecf2fa; background: #192637; border: 1px solid #304157; padding: 5px; }
    """)
    app.setWindowIcon(make_icon("on"))


class Landscape(QWidget):
    """A wireframe ridge drawn in logical pixels, shared by startup and VPN status."""

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bounds = QRectF(self.rect()).adjusted(.5, .5, -.5, -.5)
        path = QPainterPath()
        path.addRoundedRect(bounds, 12, 12)
        p.setClipPath(path)
        w, h = self.width(), self.height()
        bg = QLinearGradient(0, 0, w, h)
        bg.setColorAt(0, QColor("#142235"))
        bg.setColorAt(.68, QColor("#102a2e"))
        bg.setColorAt(1, QColor("#122031"))
        p.fillPath(path, bg)
        p.setPen(QColor("#26424b"))
        for x in range(w // 3, w, 18):
            for y in range(10, h, 18):
                p.drawPoint(x, y)
        for i in range(32):
            z = i / 31
            line = QPainterPath()
            for j in range(111):
                x = j / 110
                y = .64 + .65*z - (.44-.18*z)*math.sin(9*x-2*z) - .13*math.cos(17*x+3*z)
                point = QPointF(w*(.25 + .75*x), y*h)
                if j:
                    line.lineTo(point)
                else:
                    line.moveTo(point)
            p.setPen(QPen(QColor(144, 240, 98, 145 - i*4), 1))
            p.drawPath(line)
        fade = QLinearGradient(0, 0, w, 0)
        fade.setColorAt(.30, QColor("#142235"))
        fade.setColorAt(.61, QColor("#00142235"))
        fade.setColorAt(1, QColor("#bb122031"))
        p.fillPath(path, fade)
        p.setPen(QColor("#30465a"))
        p.drawPath(path)
        p.end()


def make_icon(state: str) -> QIcon:
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#142235"))
    p.drawRoundedRect(1, 1, 62, 62, 13, 13)
    col = QColor({"on": HTB_GREEN, "connecting": "#ffc45e"}.get(state, "#9caec2"))
    p.setPen(QPen(col, 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(18, 17, 18, 47)
    p.drawLine(40, 17, 40, 41)
    p.drawLine(18, 32, 40, 32)
    p.setPen(QPen(QColor("#142235"), 3))
    p.setBrush(col if state != "off" else QColor("#ff777d"))
    p.drawEllipse(42, 42, 19, 19)
    p.end()
    return QIcon(pm)


def copy_text(t: str) -> None:
    QApplication.clipboard().setText(t)


def msg_label() -> QLabel:
    lbl = QLabel()
    lbl.setTextFormat(Qt.TextFormat.PlainText)
    lbl.setWordWrap(True)
    return lbl


def set_msg(label: QLabel, ok: bool, text: str) -> None:
    label.setStyleSheet(f"color: {HTB_GREEN if ok else '#ff9396'};")
    label.setText(text)
