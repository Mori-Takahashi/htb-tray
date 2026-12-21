"""Hosts management window."""
import copy
import ipaddress
import time

from PyQt6.QtCore import Qt, QTimer, QUrl
from PyQt6.QtGui import QColor, QDesktopServices, QFont, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core import (
    HOSTS_FILE,
    connection_info,
    entry_matches,
    format_duration,
    merge_note,
    parse_tokens,
)
from ..i18n import tr, translate_helper
from .theme import HTB_GREEN, copy_text, make_icon, msg_label, set_msg


class HostsWindow(QWidget):
    def __init__(self, tray):
        super().__init__()
        self.tray, self.store = tray, tray.store
        self._loading = False
        self._undo = None
        self._undo_expect = None
        self.setAcceptDrops(True)
        self.setWindowTitle(tr("hosts.title"))
        self.setWindowIcon(make_icon("on"))
        self.resize(900, 520)
        v = QVBoxLayout(self)

        top = QHBoxLayout()
        self.vpn_lbl = QLabel()
        self.vpn_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        b_copy = QPushButton(tr("hosts.copy_tun"))
        b_copy.clicked.connect(tray.copy_tun_ip)
        self.b_vpn = QPushButton()
        self.b_vpn.clicked.connect(self.vpn_button)
        top.addWidget(self.vpn_lbl, 1)
        top.addWidget(b_copy)
        top.addWidget(self.b_vpn)
        v.addLayout(top)

        add = QHBoxLayout()
        self.ip = QLineEdit(tray.cfg["last_ip"])
        self.ip.setPlaceholderText(tr("hosts.ph_ip"))
        self.hosts = QLineEdit()
        self.hosts.setPlaceholderText(tr("hosts.ph_hosts"))
        self.note = QLineEdit()
        self.note.setPlaceholderText(tr("hosts.ph_note"))
        b_add = QPushButton(tr("hosts.add"))
        b_add.setObjectName("primary")
        b_add.clicked.connect(self.quick_add)
        for w in (self.ip, self.hosts, self.note):
            w.setAcceptDrops(False)
            w.returnPressed.connect(self.quick_add)
        add.addWidget(self.ip, 2)
        add.addWidget(self.hosts, 4)
        add.addWidget(self.note, 2)
        add.addWidget(b_add)
        v.addLayout(add)

        self.filter = QLineEdit()
        self.filter.setPlaceholderText(tr("hosts.filter_ph"))
        self.filter.setClearButtonEnabled(True)
        self.filter.setAcceptDrops(False)
        self.filter.textChanged.connect(self.apply_filter)
        v.addWidget(self.filter)

        cols = [tr("hosts.col_active"), tr("hosts.col_ip"), tr("hosts.col_hosts"), tr("hosts.col_note")]
        self.table = QTableWidget(0, len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked
                                   | QAbstractItemView.EditTrigger.EditKeyPressed)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(3, 220)
        self.table.itemChanged.connect(self.on_item_changed)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.context_menu)
        v.addWidget(self.table, 1)

        bot = QHBoxLayout()
        b_del = QPushButton(tr("hosts.delete"))
        b_del.clicked.connect(self.delete_selected)
        self.b_imp = QPushButton()
        self.b_imp.clicked.connect(self.import_external)
        b_raw = QPushButton(tr("hosts.view_raw"))
        b_raw.clicked.connect(self.show_raw)
        bot.addWidget(b_del)
        bot.addWidget(self.b_imp)
        bot.addWidget(b_raw)
        bot.addStretch(1)
        v.addLayout(bot)
        st = QHBoxLayout()
        self.msg = msg_label()
        self.b_undo = QPushButton(tr("hosts.undo"))
        self.b_undo.clicked.connect(self.undo)
        self.b_undo.hide()
        self._undo_timer = QTimer(self)
        self._undo_timer.setSingleShot(True)
        self._undo_timer.timeout.connect(self._drop_undo)
        st.addWidget(self.msg, 1)
        st.addWidget(self.b_undo)
        v.addLayout(st)
        v.addWidget(QLabel(f"<small style='color:#6b778a'>{tr('hosts.hint')}</small>"))

        QShortcut(QKeySequence(QKeySequence.StandardKey.Delete), self.table, self.delete_selected)
        QShortcut(QKeySequence("Ctrl+L"), self, lambda: (self.ip.setFocus(), self.ip.selectAll()))
        QShortcut(QKeySequence("Ctrl+F"), self, lambda: (self.filter.setFocus(), self.filter.selectAll()))
        QShortcut(QKeySequence("Ctrl+Z"), self, self.undo)
        QShortcut(QKeySequence("Ctrl+N"), self, self.hosts.setFocus)
        QShortcut(QKeySequence("Escape"), self, self.close)
        self.store.listeners.append(self.refresh)
        self.refresh()
        self.update_vpn()

    # ---- display
    def refresh(self):
        self._loading = True
        self.table.setRowCount(0)
        for e in self.store.entries:
            r = self.table.rowCount()
            self.table.insertRow(r)
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled
                         | Qt.ItemFlag.ItemIsSelectable)
            chk.setCheckState(Qt.CheckState.Checked if e["enabled"] else Qt.CheckState.Unchecked)
            self.table.setItem(r, 0, chk)
            for c, val in ((1, e["ip"]), (2, " ".join(e["hosts"])), (3, e["note"])):
                it = QTableWidgetItem(val)
                if not e["enabled"]:
                    it.setForeground(QColor("#6b778a"))
                self.table.setItem(r, c, it)
        self._loading = False
        if self._undo_expect is not None and self.store.entries != self._undo_expect:
            self._drop_undo()
        self.apply_filter()
        n = len(self.store.importable())
        self.b_imp.setText(tr("hosts.import", n=n))
        self.b_imp.setEnabled(n > 0)

    def apply_filter(self):
        q = self.filter.text()
        for r, e in enumerate(self.store.entries):
            self.table.setRowHidden(r, not entry_matches(e, q))

    def update_vpn(self):
        t = self.tray
        if t.ip:
            self.vpn_lbl.setText(f"<b style='color:{HTB_GREEN}'>{tr('hosts.vpn_up')}</b> &nbsp; "
                                 f"{t.iface} <b>{t.ip}</b>{self._conn_suffix()}")
            self.b_vpn.setText(tr("hosts.disconnect"))
        elif t.connecting_until:
            self.vpn_lbl.setText(f"<b style='color:#ffaf00'>{tr('hosts.vpn_connecting')}</b>")
            self.b_vpn.setText(tr("hosts.cancel"))
        else:
            self.vpn_lbl.setText(f"<b style='color:#ff6b6b'>{tr('hosts.vpn_down')}</b>")
            self.b_vpn.setText(tr("hosts.connect"))

    def _conn_suffix(self):
        profile, start = connection_info(self.tray.cfg)
        parts = [p for p in (profile, format_duration(max(0, time.time() - start)) if start else None) if p]
        return f"  ({' · '.join(parts)})" if parts else ""

    def vpn_button(self):
        if self.tray.ip or self.tray.connecting_until:
            self.tray.disconnect_vpn()
        else:
            self.tray.menu.popup(self.b_vpn.mapToGlobal(self.b_vpn.rect().bottomLeft()))

    # ---- actions
    def quick_add(self):
        ok, msg, ip = self.store.add(self.ip.text(), self.hosts.text(), self.note.text())
        set_msg(self.msg, ok, msg)
        if ok:
            self._drop_undo()
            self.tray.cfg["last_ip"] = ip
            self.ip.setText(ip)
            self.hosts.clear()
            self.note.clear()
            self.hosts.setFocus()
            for r in range(self.table.rowCount()):
                if self.table.item(r, 1).text() == ip:
                    self.table.selectRow(r)

    def collect(self):
        entries = []
        for r in range(self.table.rowCount()):
            ip_txt = self.table.item(r, 1).text().strip()
            try:
                ip = str(ipaddress.ip_address(ip_txt))
            except ValueError:
                raise ValueError(tr("hosts.row_bad_ip", n=r + 1, ip=ip_txt))
            try:
                _, hosts, ports = parse_tokens(self.table.item(r, 2).text(), self.tray.cfg["htb_suffix"])
            except ValueError as ex:
                raise ValueError(tr("hosts.row_err", n=r + 1, err=ex))
            if not hosts:
                raise ValueError(tr("hosts.row_no_hosts", n=r + 1))
            note = merge_note(self.table.item(r, 3).text(), ",".join(ports))
            enabled = self.table.item(r, 0).checkState() == Qt.CheckState.Checked
            entries.append({"ip": ip, "hosts": hosts, "note": note, "enabled": enabled})
        return entries

    def write(self, entries, extra_remove=(), what=None):
        what = what or tr("hosts.saved")
        ok, msg = self.store.save(entries, extra_remove)
        msg = translate_helper(msg)
        set_msg(self.msg, ok, f"{what}: {msg}" if ok else msg)
        if ok and self._undo is not None:
            self._undo_expect = copy.deepcopy(self.store.entries)
            self.b_undo.show()
            self._undo_timer.start(10000)
        else:
            self._drop_undo()

    def _snapshot(self):
        self._undo = copy.deepcopy(self.store.entries)
        self._undo_expect = None

    def _drop_undo(self):
        self._undo = None
        self._undo_expect = None
        self.b_undo.hide()

    def undo(self):
        if self._undo is None:
            return
        if self._undo_expect is not None and self.store.entries != self._undo_expect:
            self._drop_undo()
            return
        snap = self._undo
        self._drop_undo()
        self._undo_timer.stop()
        ok, msg = self.store.save(snap)
        msg = translate_helper(msg)
        set_msg(self.msg, ok, f"{tr('hosts.undone')}: {msg}" if ok else msg)

    def on_item_changed(self, _item):
        if self._loading:
            return
        try:
            entries = self.collect()
        except ValueError as ex:
            set_msg(self.msg, False, str(ex))
            QTimer.singleShot(0, self.refresh)
            return
        self._drop_undo()
        self.write(entries)

    def selected_rows(self):
        return sorted({i.row() for i in self.table.selectedIndexes()})

    def delete_selected(self):
        rows = [r for r in self.selected_rows() if not self.table.isRowHidden(r)]
        if not rows:
            return
        self._snapshot()
        entries = copy.deepcopy(self.store.entries)
        gone = [entries[r]["ip"] for r in rows]
        entries = [e for i, e in enumerate(entries) if i not in rows]
        self.write(entries, what=tr("hosts.deleted", ips=", ".join(gone)))

    def import_external(self):
        imp = self.store.importable()
        if not imp:
            return
        txt = "\n".join(f"{e['ip']}  {' '.join(e['hosts'])}" for e in imp)
        if QMessageBox.question(self, tr("hosts.import_title"),
                                tr("hosts.import_body") + txt
                                ) != QMessageBox.StandardButton.Yes:
            return
        entries = copy.deepcopy(self.store.entries)
        for e in imp:
            tgt = next((x for x in entries if x["ip"] == e["ip"]), None)
            if tgt:
                tgt["hosts"] += [h for h in e["hosts"] if h not in tgt["hosts"]]
                tgt["note"] = merge_note(tgt["note"], e["note"])
            else:
                entries.append(dict(e, enabled=True))
        self._drop_undo()
        self.write(entries, [h for e in imp for h in e["hosts"]], tr("hosts.imported"))

    @staticmethod
    def _ovpn_paths(mime):
        return [u.toLocalFile() for u in mime.urls()
                if u.isLocalFile() and u.toLocalFile().lower().endswith((".ovpn", ".conf"))]

    def dragEnterEvent(self, ev):
        if self._ovpn_paths(ev.mimeData()):
            ev.acceptProposedAction()

    def dropEvent(self, ev):
        paths = self._ovpn_paths(ev.mimeData())
        if paths:
            ev.acceptProposedAction()
            self.tray.connect_vpn(paths[0])

    def context_menu(self, pos):
        r = self.table.rowAt(pos.y())
        if r < 0 or r >= len(self.store.entries):
            return
        e = self.store.entries[r]
        m = QMenu(self)
        m.addAction(tr("hosts.ctx_copy_ip", ip=e["ip"]), lambda: copy_text(e["ip"]))
        m.addAction(tr("hosts.ctx_copy_hosts"), lambda: copy_text(" ".join(e["hosts"])))
        m.addAction(tr("hosts.ctx_copy_line"), lambda: copy_text(f"{e['ip']}\t{' '.join(e['hosts'])}"))
        self.tray.copy_menu(m, e, tr("hosts.ctx_copy_cmd"))
        m.addSeparator()
        for h in e["hosts"][:10]:
            m.addAction(tr("hosts.ctx_open", h=h), lambda h=h: QDesktopServices.openUrl(QUrl(f"http://{h}")))
        m.addSeparator()
        m.addAction(tr("hosts.ctx_delete"), self.delete_selected)
        m.exec(self.table.viewport().mapToGlobal(pos))

    def show_raw(self):
        d = QDialog(self)
        d.setWindowTitle("/etc/hosts")
        d.resize(700, 500)
        lay = QVBoxLayout(d)
        try:
            content = HOSTS_FILE.read_text(errors="replace")
        except OSError as ex:
            content = str(ex)
        t = QPlainTextEdit(content)
        t.setReadOnly(True)
        t.setFont(QFont("Monospace", 10))
        lay.addWidget(t)
        d.exec()

    def open(self):
        self.refresh()
        self.update_vpn()
        self.show()
        self.raise_()
        self.activateWindow()
        self.hosts.setFocus()

    def closeEvent(self, ev):
        if self.tray.has_tray:
            ev.ignore()
            self.hide()
        else:
            ev.accept()
            QApplication.quit()
