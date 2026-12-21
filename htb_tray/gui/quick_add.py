"""Quick-add dialog."""
import ipaddress

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout

from ..i18n import tr
from .theme import msg_label, set_msg


class QuickAdd(QDialog):
    def __init__(self, tray):
        super().__init__()
        self.tray = tray
        self.setWindowTitle(tr("quick.title"))
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        self.setMinimumWidth(520)
        v = QVBoxLayout(self)
        v.addWidget(QLabel(tr("quick.help")))
        self.ip = QLineEdit()
        self.ip.setPlaceholderText("192.0.2.x")
        self.hosts = QLineEdit()
        self.hosts.setPlaceholderText(tr("quick.ph_hosts"))
        self.note = QLineEdit()
        self.note.setPlaceholderText(tr("quick.ph_note"))
        h = QHBoxLayout()
        h.addWidget(self.ip, 2)
        h.addWidget(self.hosts, 4)
        h.addWidget(self.note, 2)
        v.addLayout(h)
        self.msg = msg_label()
        v.addWidget(self.msg)
        for w in (self.ip, self.hosts, self.note):
            w.returnPressed.connect(self.submit)
        clip = QApplication.clipboard().text().strip()
        try:
            self.ip.setText(str(ipaddress.ip_address(clip)))
        except ValueError:
            self.ip.setText(tray.cfg["last_ip"])
        self.hosts.setFocus()

    def submit(self):
        ok, msg, ip = self.tray.store.add(self.ip.text(), self.hosts.text(), self.note.text())
        if ok:
            self.tray.cfg["last_ip"] = ip
            self.tray.notify(tr("quick.saved"), msg)
            self.accept()
        else:
            set_msg(self.msg, False, msg)
