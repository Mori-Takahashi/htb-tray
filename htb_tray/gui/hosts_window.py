"""Hosts management window."""
import copy
import ipaddress
import time
from html import escape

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
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import __version__
from ..core import (
    HOSTS_FILE,
    connection_info,
    entry_matches,
    format_duration,
    merge_note,
    parse_tokens,
)
from ..i18n import tr, translate_helper
from .theme import HTB_GREEN, MUTED, Landscape, copy_text, make_icon, mono, msg_label, set_msg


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
        self.resize(970, 640)
        v = QVBoxLayout(self)
        v.setContentsMargins(22, 16, 22, 14)
        v.setSpacing(12)

        nav = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(make_icon("on").pixmap(34, 34))
        nav.addWidget(logo)
        nav.addWidget(QLabel("htb-tray", objectName="brand"))
        nav.addWidget(QLabel(f"v{__version__}", objectName="tag"))
        nav.addStretch()
        for label, slot in (("tools.button", lambda: tray.show_tools()),
                            ("log.title", lambda: tray.show_log()),
                            ("menu.settings", lambda: tray.open_settings())):
            button = QPushButton(tr(label))
            button.clicked.connect(slot)
            nav.addWidget(button)
        v.addLayout(nav)

        banner = Landscape()
        top = QHBoxLayout(banner)
        top.setContentsMargins(20, 15, 20, 15)
        info = QVBoxLayout()
        self.status = QLabel()
        self.status.setFont(mono())
        info.addWidget(self.status)
        self.vpn_lbl = QLabel()
        self.vpn_lbl.setTextFormat(Qt.TextFormat.RichText)
        self.vpn_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.vpn_lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        info.addWidget(self.vpn_lbl)
        top.addLayout(info, 1)
        self.b_copy = QPushButton(tr("hosts.copy_tun"))
        self.b_copy.clicked.connect(self.copy_vpn)
        self.b_vpn = QPushButton()
        self.b_vpn.clicked.connect(self.vpn_button)
        top.addWidget(self.b_copy)
        top.addWidget(self.b_vpn)
        v.addWidget(banner)

        head = QHBoxLayout()
        head.addWidget(QLabel("Hosts", objectName="section"))
        self.count = QLabel(objectName="muted")
        head.addWidget(self.count)
        head.addStretch()
        self.filter = QLineEdit()
        self.filter.setMinimumWidth(240)
        self.filter.setPlaceholderText(tr("hosts.filter_ph"))
        self.filter.setClearButtonEnabled(True)
        self.filter.setAcceptDrops(False)
        self.filter.textChanged.connect(self.apply_filter)
        head.addWidget(self.filter)
        v.addLayout(head)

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

        cols = [tr("hosts.col_active"), tr("hosts.col_ip"), tr("hosts.col_hosts"), tr("hosts.col_note")]
        self.table = QTableWidget(0, len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(38)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked
                                   | QAbstractItemView.EditTrigger.EditKeyPressed)
        hh = self.table.horizontalHeader()
        hh.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(3, 220)
        self.table.itemChanged.connect(self.on_item_changed)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.context_menu)
        self.empty = QLabel(self.table.viewport(), objectName="muted")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        placeholder = QVBoxLayout(self.table.viewport())
        placeholder.addWidget(self.empty)
        v.addWidget(self.table, 1)

        bot = QHBoxLayout()
        self.b_del = QPushButton(tr("hosts.delete"), objectName="danger")
        self.b_del.clicked.connect(self.delete_selected)
        self.table.itemSelectionChanged.connect(self.selection_changed)
        self.b_imp = QPushButton()
        self.b_imp.clicked.connect(self.import_external)
        b_raw = QPushButton(tr("hosts.view_raw"))
        b_raw.clicked.connect(self.show_raw)
        bot.addWidget(self.b_del)
        bot.addWidget(self.b_imp)
        bot.addWidget(b_raw)
        bot.addStretch(1)
        bot.addWidget(QLabel(tr("hosts.edit_hint"), objectName="muted"))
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
        self.key_hint = QLabel(tr("hosts.keys"), objectName="muted")
        self.key_hint.setWordWrap(True)
        st.addWidget(self.key_hint, 1)
        self.msg.hide()
        self.feedback = QTimer(self, singleShot=True)
        self.feedback.timeout.connect(self.msg.hide)
        self.feedback.timeout.connect(self.key_hint.show)

        QShortcut(QKeySequence(QKeySequence.StandardKey.Delete), self.table, self.delete_selected)
        QShortcut(QKeySequence("Ctrl+L"), self, lambda: (self.ip.setFocus(), self.ip.selectAll()))
        QShortcut(QKeySequence("Ctrl+F"), self, lambda: (self.filter.setFocus(), self.filter.selectAll()))
        QShortcut(QKeySequence("Ctrl+Z"), self, self.undo)
        QShortcut(QKeySequence("Ctrl+N"), self, self.hosts.setFocus)
        QShortcut(QKeySequence("Ctrl+I"), self, self.copy_vpn)
        QShortcut(QKeySequence("Ctrl+K"), self, lambda: tray.show_tools())
        QShortcut(QKeySequence("Alt+N"), self, lambda: tray.show_tools(1))
        QShortcut(QKeySequence("Alt+C"), self, lambda: tray.show_tools(2))
        QShortcut(QKeySequence("Ctrl+,"), self, lambda: tray.open_settings())
        QShortcut(QKeySequence("Ctrl+Shift+L"), self, lambda: tray.show_log())
        QShortcut(QKeySequence("Escape"), self, self.close)
        self.store.listeners.append(self.refresh)
        self.refresh()
        self.update_vpn()

    def message(self, ok, text):
        self.key_hint.hide()
        set_msg(self.msg, ok, text)
        self.msg.show()
        self.feedback.start(10000)

    def copy_vpn(self):
        if self.tray.ip:
            self.tray.copy_tun_ip()
            self.message(True, tr("tray.ip_copied"))
        else:
            self.message(False, tr("tray.no_vpn"))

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
                if c == 1:
                    it.setFont(mono())
                    it.setForeground(QColor("#8edade"))
                if not e["enabled"]:
                    it.setForeground(QColor("#8493a8"))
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
        visible = 0
        for r, e in enumerate(self.store.entries):
            match = entry_matches(e, q)
            self.table.setRowHidden(r, not match)
            visible += int(match)
        self.count.setText(f"{visible} / {len(self.store.entries)}" if q else str(visible))
        self.empty.setText(tr("hosts.no_matches" if self.store.entries else "hosts.empty"))
        self.empty.setVisible(not visible)
        self.selection_changed()

    def selection_changed(self):
        self.b_del.setEnabled(any(not self.table.isRowHidden(r) for r in self.selected_rows()))

    def update_vpn(self):
        t = self.tray
        self.b_copy.setEnabled(bool(t.ip))
        if t.ip:
            state, color, action = "vpn_up", HTB_GREEN, "disconnect"
            profile, start = connection_info(t.cfg)
            duration = format_duration(max(0, time.time() - start)) if start else None
            detail = "  ·  ".join(filter(None, (t.iface, profile if start else None, duration)))
            main = t.ip
        elif t.connecting_until:
            state, color, action = "vpn_connecting", "#ffc45e", "cancel"
            main, detail = tr("hosts.wait"), t.connecting_name
        else:
            state, color, action = "vpn_down", MUTED, "connect"
            main, detail = tr("hosts.offline"), tr("hosts.drop")
        self.status.setStyleSheet(f"color: {color};")
        self.status.setText(tr("hosts." + state).upper())
        self.vpn_lbl.setToolTip(detail)
        self.vpn_lbl.setText(
            f'<span style="font-size:25px; font-weight:bold">{escape(main)}</span><br>'
            f'<span style="color:#b4c6da">{escape(detail)}</span>')
        self.b_vpn.setText(tr("hosts." + action))
        name = "primary" if action == "connect" else "danger"
        if self.b_vpn.objectName() != name:
            self.b_vpn.setObjectName(name)
            self.b_vpn.style().polish(self.b_vpn)

    def vpn_button(self):
        if self.tray.ip or self.tray.connecting_until:
            self.tray.disconnect_vpn()
        else:
            self.tray.profiles.popup(self.b_vpn.mapToGlobal(self.b_vpn.rect().bottomLeft()))

    # ---- actions
    def quick_add(self):
        ok, msg, ip = self.store.add(self.ip.text(), self.hosts.text(), self.note.text())
        self.message(ok, msg)
        if ok:
            self._drop_undo()
            self.tray.cfg["last_ip"] = ip
            self.ip.setText(ip)
            self.filter.clear()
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
        self.message(ok, f"{what}: {msg}" if ok else msg)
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
        self.message(ok, f"{tr('hosts.undone')}: {msg}" if ok else msg)

    def on_item_changed(self, _item):
        if self._loading:
            return
        try:
            entries = self.collect()
        except ValueError as ex:
            self.message(False, str(ex))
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
