"""Settings dialog (also used as the first-run welcome dialog)."""
import copy
import subprocess

from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .. import __version__, desktop, privileged
from ..i18n import tr, translate_helper
from ..templates import DEFAULT_TEMPLATES, templates
from .theme import Landscape

LANGUAGES = ("auto", "de", "en")


def set_passwordless(on: bool) -> tuple[bool, str]:
    """Switch passwordless mode; enabling always asks for a password via pkexec."""
    helper = privileged.helper_path()
    if helper is None:
        return False, tr("settings.passwordless_missing")
    if not on:
        ok, msg = privileged.run_helper(["passwordless", "off"])
    else:
        try:
            p = subprocess.run(["pkexec", helper, "passwordless", "on"],
                               capture_output=True, text=True, timeout=180)
        except (subprocess.TimeoutExpired, OSError) as ex:
            return False, str(ex)
        ok = p.returncode == 0
        msg = (p.stdout if ok else (p.stderr or p.stdout)).strip()
        if not ok and not msg:
            msg = (tr("priv.auth_cancelled") if p.returncode in (126, 127)
                   else tr("priv.exit_code", code=p.returncode))
    privileged.reset_cache()
    return ok, msg


class SettingsDialog(QDialog):
    def __init__(self, tray, first_run: bool = False):
        super().__init__()
        self.tray = tray
        self.cfg = tray.cfg
        self.first_run = first_run
        self.setWindowTitle(tr("settings.welcome") if first_run else tr("settings.title"))
        self.resize(640, 530)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(12)
        header = Landscape()
        title = QVBoxLayout(header)
        title.setContentsMargins(16, 12, 16, 12)
        title.addWidget(QLabel(self.windowTitle(), objectName="section"))
        subtitle = tr("settings.welcome_text") if first_run else f"htb-tray   /   v{__version__}"
        title.addWidget(QLabel(subtitle, objectName="muted"))
        outer.addWidget(header)
        tabs = QTabWidget()
        outer.addWidget(tabs, 1)
        general, commands = QWidget(), QWidget()
        tabs.addTab(general, tr("settings.general"))
        tabs.addTab(commands, tr("settings.templates"))
        v = QVBoxLayout(general)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(10)
        form = QFormLayout()
        v.addLayout(form)

        self.lang = QComboBox()
        for code in LANGUAGES:
            self.lang.addItem(tr(f"settings.lang_{code}"), code)
        current = self.cfg["language"]
        self.lang.setCurrentIndex(LANGUAGES.index(current) if current in LANGUAGES else 0)
        form.addRow(tr("settings.language"), self.lang)

        self.helper_present = privileged.helper_path() is not None
        self.pw_initial = self.helper_present and privileged.passwordless_configured()
        self.cb_pw = QCheckBox(tr("settings.passwordless"))
        self.cb_pw.setChecked(self.pw_initial)
        self.cb_pw.setEnabled(self.helper_present)
        self.cb_pw.setToolTip(tr("settings.passwordless_tip") if self.helper_present
                              else tr("settings.passwordless_missing"))
        v.addWidget(self.cb_pw)
        self.pw_hint = QLabel(f"<small>{tr('settings.passwordless_pending')}</small>")
        self.pw_hint.setWordWrap(True)
        self.pw_hint.setVisible(self.helper_present and privileged.passwordless_pending())
        v.addWidget(self.pw_hint)

        self.autostart_initial = desktop.autostart_enabled()
        self.cb_auto = QCheckBox(tr("settings.autostart"))
        self.cb_auto.setChecked(self.autostart_initial)
        v.addWidget(self.cb_auto)

        self.cb_splash = QCheckBox(tr("settings.splash"))
        self.cb_splash.setChecked(self.cfg["show_splash"])
        v.addWidget(self.cb_splash)

        self.shortcut_state = desktop.shortcut_status()
        self.cb_short = QCheckBox(tr("settings.shortcut"))
        self.cb_short.setChecked(self.shortcut_state == "ours")
        v.addWidget(self.cb_short)
        if self.shortcut_state in ("unsupported", "taken"):
            self.cb_short.setEnabled(False)
            hint = QLabel(f"<small>{tr('settings.shortcut_hint')}</small>")
            hint.setWordWrap(True)
            v.addWidget(hint)

        self.cb_suffix = QCheckBox(tr("hosts.suffix"))
        self.cb_suffix.setChecked(self.cfg["htb_suffix"])
        v.addWidget(self.cb_suffix)
        self.cb_update = QCheckBox(tr("settings.update_check"))
        self.cb_update.setChecked(self.cfg["update_check"])
        v.addWidget(self.cb_update)

        self.cb_recon = QCheckBox(tr("settings.auto_reconnect"))
        self.cb_recon.setChecked(self.cfg["auto_reconnect"])
        if not (self.helper_present and privileged.passwordless_active()):
            self.cb_recon.setEnabled(False)
        self.cb_recon.setToolTip(tr("settings.auto_reconnect_tip"))
        v.addWidget(self.cb_recon)

        v.addStretch()
        v = QVBoxLayout(commands)
        v.setContentsMargins(14, 14, 14, 14)
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(self.cfg["listener_port"])
        pf = QFormLayout()
        pf.addRow(tr("settings.port"), self.port)
        v.addLayout(pf)

        help_lbl = QLabel(tr("settings.templates_help"))
        help_lbl.setWordWrap(True)
        v.addWidget(help_lbl)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels([tr("settings.tpl_name"), tr("settings.tpl_cmd")])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 160)
        v.addWidget(self.table, 1)
        self.load_templates(templates(self.cfg))
        row = QHBoxLayout()
        b_add = QPushButton(tr("settings.tpl_add"))
        b_add.clicked.connect(lambda: self.add_row("", ""))
        b_rm = QPushButton(tr("settings.tpl_remove"))
        b_rm.clicked.connect(self.remove_row)
        b_reset = QPushButton(tr("settings.tpl_reset"))
        b_reset.clicked.connect(lambda: self.load_templates(DEFAULT_TEMPLATES))
        for b in (b_add, b_rm, b_reset):
            row.addWidget(b)
        row.addStretch(1)
        v.addLayout(row)

        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        bb.button(QDialogButtonBox.StandardButton.Ok).setObjectName("primary")
        outer.addWidget(bb)

    # ---- templates table
    def add_row(self, name, cmd):
        r = self.table.rowCount()
        self.table.insertRow(r)
        self.table.setItem(r, 0, QTableWidgetItem(name))
        self.table.setItem(r, 1, QTableWidgetItem(cmd))

    def load_templates(self, items):
        self.table.setRowCount(0)
        for t in items:
            self.add_row(t["name"], t["cmd"])

    def remove_row(self):
        for r in sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True):
            self.table.removeRow(r)

    def collect_templates(self):
        out = []
        for r in range(self.table.rowCount()):
            name, cmd = self.table.item(r, 0).text().strip(), self.table.item(r, 1).text().strip()
            if name and cmd:
                out.append({"name": name, "cmd": cmd})
        return out

    # ---- apply
    def accept(self):
        cfg = self.cfg
        lang = self.lang.currentData()
        lang_changed = lang != cfg["language"]
        cfg["language"] = lang
        cfg["show_splash"] = self.cb_splash.isChecked()
        cfg["htb_suffix"] = self.cb_suffix.isChecked()
        cfg["update_check"] = self.cb_update.isChecked()
        if self.cb_recon.isEnabled():
            cfg["auto_reconnect"] = self.cb_recon.isChecked()
        cfg["listener_port"] = self.port.value()
        tpls = self.collect_templates()
        cfg["templates"] = None if tpls == DEFAULT_TEMPLATES or not tpls else copy.deepcopy(tpls)
        cfg["setup_done"] = True

        if self.cb_pw.isEnabled() and self.cb_pw.isChecked() != self.pw_initial:
            ok, msg = set_passwordless(self.cb_pw.isChecked())
            if not ok:
                QMessageBox.warning(self, tr("settings.passwordless_failed"), translate_helper(msg))
            else:
                text = "\n".join(x for x in (translate_helper(msg), tr("settings.relogin")) if x)
                QMessageBox.information(self, "htb-tray", text)
        if self.cb_auto.isChecked() != self.autostart_initial:
            try:
                desktop.set_autostart(self.cb_auto.isChecked())
            except OSError as ex:
                QMessageBox.warning(self, "htb-tray", str(ex))
        if self.cb_short.isEnabled() and self.cb_short.isChecked() != (self.shortcut_state == "ours"):
            if not desktop.set_shortcut(self.cb_short.isChecked()):
                QMessageBox.warning(self, "htb-tray", tr("settings.shortcut_failed"))
        if lang_changed:
            QMessageBox.information(self, "htb-tray", tr("settings.restart_note"))
        self.tray.rebuild_menu(force=True)
        super().accept()

    def reject(self):
        if self.first_run:
            self.cfg["setup_done"] = True  # no nagging
        super().reject()
