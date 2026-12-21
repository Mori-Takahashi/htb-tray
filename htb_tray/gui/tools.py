"""Keyboard-driven clipboard for local diagnostics, independent of host templates."""
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from ..i18n import tr
from .theme import HTB_GREEN, copy_text, mono

# Keep the destination fixed to loopback. Only the numeric port comes from the UI.
COMMANDS = (
    ("Nmap", "ipv4", "nmap -n -sT -p {port} 127.0.0.1"),
    ("Nmap", "ipv6", "nmap -6 -n -sT -p {port} ::1"),
    ("Nmap", "interfaces", "nmap --iflist"),
    ("Nmap", "version", "nmap --version"),
    ("Nmap", "help", "nmap --help"),
    ("Netcat", "ipv4", "nc -nzv -w 2 127.0.0.1 {port}"),
    ("Netcat", "ipv6", "nc -6 -nzv -w 2 ::1 {port}"),
    ("Netcat", "help", "nc -h"),
    ("Netcat", "manual", "man nc"),
)


class ToolsDialog(QDialog):
    def __init__(self, port):
        super().__init__()
        self.setWindowTitle(tr("tools.title"))
        self.resize(690, 540)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        layout.addWidget(QLabel(tr("tools.title"), objectName="section"))
        layout.addWidget(QLabel(tr("tools.hint"), objectName="muted"))
        bar = QHBoxLayout()
        self.groups = QButtonGroup(self)
        for i, title in enumerate((tr("tools.all"), "Nmap", "Netcat")):
            button = QPushButton(title)
            button.setAutoDefault(False)
            button.setCheckable(True)
            self.groups.addButton(button, i)
            bar.addWidget(button)
        self.groups.button(0).setChecked(True)
        self.groups.idClicked.connect(self.populate)
        bar.addStretch()
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(port)
        label = QLabel(tr("tools.port"))
        label.setBuddy(self.port)
        bar.addWidget(label)
        bar.addWidget(self.port)
        layout.addLayout(bar)
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText(tr("tools.search"))
        layout.addWidget(self.search)
        self.table = QTableWidget(0, 3)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.horizontalHeader().hide()
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        for col in (0, 2):
            self.table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self.table, 1)
        self.status = QLabel(objectName="muted")
        layout.addWidget(self.status)
        self.reset = QTimer(self, singleShot=True)
        self.reset.timeout.connect(self.show_hint)
        self.port.valueChanged.connect(self.populate)
        self.search.textChanged.connect(self.populate)
        self.search.returnPressed.connect(lambda: self.copy_row(0))
        self.table.cellClicked.connect(self.copy_row)
        self.table.cellActivated.connect(self.copy_row)
        for row in range(len(COMMANDS)):
            QShortcut(QKeySequence(f"Ctrl+{row+1}"), self, lambda row=row: self.copy_row(row))
        QShortcut(QKeySequence("Ctrl+F"), self, self.search.setFocus)
        self.populate()

    def display(self, group=0):
        self.groups.button(group).setChecked(True)
        self.search.clear()
        self.populate()
        self.show()
        self.raise_()
        self.activateWindow()
        self.search.setFocus()

    def populate(self):
        group = self.groups.checkedId()
        query = self.search.text().casefold().split()
        self.table.setRowCount(0)
        for tool, key, template in COMMANDS:
            if group and tool != self.groups.button(group).text():
                continue
            label = f"{tool}  ·  {tr('tools.' + key)}"
            command = template.format(port=self.port.value())
            if not all(word in f"{label} {command}".casefold() for word in query):
                continue
            row = self.table.rowCount()
            self.table.insertRow(row)
            for col, value in enumerate((label, command, tr("tools.key", n=row+1))):
                item = QTableWidgetItem(value)
                if col:
                    item.setFont(mono())
                if col == 1:
                    item.setForeground(QColor(HTB_GREEN))
                item.setToolTip(command)
                self.table.setItem(row, col, item)
        self.show_hint()

    def show_hint(self):
        self.status.setText(tr("tools.keys" if self.table.rowCount() else "tools.empty"))

    def copy_row(self, row, column=0):
        if 0 <= row < self.table.rowCount():
            command = self.table.item(row, 1).text()
            copy_text(command)
            self.table.selectRow(row)
            self.status.setText(tr("tools.copied", cmd=command))
            self.reset.start(2300)
