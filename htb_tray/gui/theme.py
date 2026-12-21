"""Palette, stylesheet, icons and small widget helpers."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPalette, QPixmap
from PyQt6.QtWidgets import QApplication, QLabel

HTB_GREEN = "#9fef00"


def apply(app: QApplication) -> None:
    app.setStyle("Fusion")
    pal = QPalette()
    for role, col in [(QPalette.ColorRole.Window, "#141d2b"), (QPalette.ColorRole.WindowText, "#e0e6ef"),
                      (QPalette.ColorRole.Base, "#1a2332"), (QPalette.ColorRole.AlternateBase, "#202b3d"),
                      (QPalette.ColorRole.Text, "#e0e6ef"), (QPalette.ColorRole.Button, "#202b3d"),
                      (QPalette.ColorRole.ButtonText, "#e0e6ef"), (QPalette.ColorRole.Highlight, "#3d5a1a"),
                      (QPalette.ColorRole.HighlightedText, "#ffffff"),
                      (QPalette.ColorRole.ToolTipBase, "#202b3d"),
                      (QPalette.ColorRole.ToolTipText, "#e0e6ef"),
                      (QPalette.ColorRole.PlaceholderText, "#6b778a")]:
        pal.setColor(role, QColor(col))
    app.setPalette(pal)
    app.setStyleSheet(f"""
        QPushButton {{ padding: 5px 12px; border: 1px solid #2f3d52; border-radius: 4px; }}
        QPushButton:hover {{ border-color: {HTB_GREEN}; }}
        QPushButton#primary {{ background: {HTB_GREEN}; color: #141d2b; font-weight: bold; border: none; }}
        QLineEdit {{ padding: 5px; border: 1px solid #2f3d52; border-radius: 4px; }}
        QLineEdit:focus {{ border-color: {HTB_GREEN}; }}
        QTableWidget {{ gridline-color: #2a3547; }}
        QHeaderView::section {{ background: #202b3d; padding: 4px; border: none; }}
    """)


def make_icon(state: str) -> QIcon:  # state: on / connecting / off
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#141d2b"))
    p.drawRoundedRect(2, 2, 60, 60, 14, 14)
    col = QColor({"on": HTB_GREEN, "connecting": "#ffaf00"}.get(state, "#8a94a6"))
    p.setPen(col)
    f = QFont("Sans", 30)
    f.setWeight(QFont.Weight.Black)
    p.setFont(f)
    p.drawText(pm.rect().adjusted(0, -2, 0, 0), Qt.AlignmentFlag.AlignCenter, "H")
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor({"on": HTB_GREEN, "connecting": "#ffaf00"}.get(state, "#ff3e3e")))
    p.drawEllipse(42, 42, 18, 18)
    p.end()
    return QIcon(pm)


def copy_text(t: str) -> None:
    QApplication.clipboard().setText(t)


def msg_label() -> QLabel:
    lbl = QLabel()
    lbl.setWordWrap(True)
    return lbl


def set_msg(label: QLabel, ok: bool, text: str) -> None:
    label.setStyleSheet(f"color: {HTB_GREEN if ok else '#ff6b6b'};")
    label.setText(text)
