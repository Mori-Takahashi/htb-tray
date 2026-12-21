"""System tray icon, menu and VPN actions."""
import json
import time
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QApplication, QFileDialog, QMenu, QMessageBox, QSystemTrayIcon

from .. import __version__, desktop, updater
from ..core import Config, HostsStore, Reconnector, find_ovpn, openvpn_pids, own_openvpn_pid, vpn_status
from ..i18n import tr, translate_helper
from ..privileged import passwordless_active, run_helper
from ..templates import render, templates
from .hosts_window import HostsWindow
from .log_window import LogWindow
from .quick_add import QuickAdd
from .settings import SettingsDialog
from .theme import copy_text, make_icon
from .tools import ToolsDialog
from .update_dialog import UpdateChecker


class Tray:
    def __init__(self, auto_update=True):
        self.cfg = Config()
        self.store = HostsStore(self.cfg)
        self.iface = self.ip = None
        self.connecting_until = 0
        self.connecting_name = ""
        self.first_tick = True
        self.reconnector = Reconnector()
        self._sig = None
        self.window = None
        self.logwin = None
        self.tools = None
        self.quick = None
        self.settings = None
        self.before_restart = None  # set by run_gui: closes the single-instance socket
        self.updates = UpdateChecker(self)
        self.has_tray = QSystemTrayIcon.isSystemTrayAvailable()
        self.tray = QSystemTrayIcon(make_icon("off"))
        self.tray.activated.connect(self.on_activated)
        self.menu = QMenu()
        self.tray.setContextMenu(self.menu)
        self.store.listeners.append(lambda: self.rebuild_menu(force=True))
        self.timer = QTimer()
        self.timer.timeout.connect(self.tick)
        self.timer.start(2000)
        self.tick()
        self.tray.show()
        if auto_update and desktop.is_packaged() and not self.cfg["legacy_migrated"]:
            try:
                done, ok = desktop.migrate_legacy(Path.home())
                if done:
                    self.notify("htb-tray", tr("migrate.done"))
                if ok:
                    self.cfg["legacy_migrated"] = True
            except Exception:  # never block tray start on migration
                pass
        if auto_update:
            self.update_timer = QTimer(self.tray)
            self.update_timer.timeout.connect(self.check_if_due)
            self.update_timer.start(15 * 60 * 1000)
            QTimer.singleShot(5000, self.check_if_due)

    def check_if_due(self):
        if self.cfg["setup_done"] and updater.should_auto_check(self.cfg, time.time()):
            self.updates.check(manual=False)

    def notify(self, title, text, warn=False):
        if self.has_tray:
            self.tray.showMessage(title, text, QSystemTrayIcon.MessageIcon.Warning if warn
                                  else QSystemTrayIcon.MessageIcon.Information, 4000)

    # ---- state
    def tick(self):
        iface, ip = vpn_status()
        if not self.first_tick:
            if ip and not self.ip:
                self.notify(tr("tray.vpn_up"), f"{iface}: {ip}")
            elif not ip and self.ip:
                self.notify(tr("tray.vpn_down"), tr("tray.iface_gone", iface=self.iface), warn=True)
        if ip:
            self.connecting_until = 0
        elif self.connecting_until and time.time() > self.connecting_until:
            self.connecting_until = 0
            self.notify(tr("tray.no_conn"), tr("tray.no_conn_body"), warn=True)
        self.first_tick = False
        self.iface, self.ip = iface, ip
        self.auto_reconnect(bool(ip))
        self.store.poll()
        state = "on" if ip else ("connecting" if self.connecting_until else "off")
        self.tray.setIcon(make_icon(state))
        self.tray.setToolTip(tr("tray.tip_up", iface=iface, ip=ip) if ip else
                             (tr("tray.tip_connecting") if self.connecting_until else tr("tray.tip_down")))
        self.rebuild_menu()
        if self.window:
            self.window.update_vpn()

    def auto_reconnect(self, connected):
        if not (self.cfg["auto_reconnect"] and passwordless_active()):
            return
        pid = own_openvpn_pid()
        action = self.reconnector.tick(time.time(), pid is not None and pid in openvpn_pids(), connected)
        if action == "reconnect" and self.cfg["recent"]:
            self.notify("HTB VPN", tr("vpn.reconnect_try", n=self.reconnector.attempts), warn=True)
            self.connect_vpn(self.cfg["recent"][0], auto=True)
        elif action == "give_up":
            self.notify("HTB VPN", tr("vpn.reconnect_giveup"), warn=True)

    def rebuild_menu(self, force=False):
        ovpns = find_ovpn(self.cfg)
        sig = (self.iface, self.ip, bool(self.connecting_until), tuple(ovpns),
               json.dumps(self.store.entries), self.cfg["last_ip"], self.cfg["listener_port"],
               json.dumps(templates(self.cfg)))
        if sig == self._sig and not force:
            return
        self._sig = sig
        m = self.menu
        m.clear()
        for old in m.findChildren(QMenu, options=Qt.FindChildOption.FindDirectChildrenOnly):
            old.deleteLater()
        if self.ip:
            a = m.addAction(tr("menu.connected", iface=self.iface, ip=self.ip))
        elif self.connecting_until:
            a = m.addAction(tr("menu.connecting", name=self.connecting_name))
        else:
            a = m.addAction(tr("menu.disconnected"))
        a.setEnabled(False)
        if self.ip:
            m.addAction(tr("menu.copy_tun", ip=self.ip), self.copy_tun_ip)
        m.addSeparator()

        sub = self.profiles = m.addMenu(tr("menu.connect"))
        for p in ovpns:
            label = Path(p).name + ("   ✓" if self.cfg["recent"][:1] == [p] else "")
            sub.addAction(label, lambda p=p: self.connect_vpn(p))
        if ovpns:
            sub.addSeparator()
        sub.addAction(tr("menu.choose_ovpn"), self.choose_ovpn)
        if self.ip or self.connecting_until or openvpn_pids():
            m.addAction(tr("menu.disconnect"), self.disconnect_vpn)
        m.addAction(tr("menu.show_log"), self.show_log)
        m.addSeparator()

        m.addAction(tr("tools.title"), lambda: self.show_tools())
        m.addAction(tr("menu.add_host"), self.quick_add)
        m.addAction(tr("menu.manage_hosts"), self.show_window)
        last = next((e for e in self.store.entries if e["ip"] == self.cfg["last_ip"]), None)
        if last:
            self.copy_menu(m, last, tr("menu.copy_cmd", host=last["hosts"][0]))
        active = [e for e in self.store.entries if e["enabled"]]
        if active:
            hs = m.addMenu(tr("menu.hosts", n=len(active)))
            for e in active:
                em = hs.addMenu(f"{e['hosts'][0]}   {e['ip']}")
                em.addAction(tr("menu.copy_ip", ip=e["ip"]), lambda e=e: copy_text(e["ip"]))
                for h in e["hosts"][:8]:
                    em.addAction(tr("menu.copy_host", h=h), lambda h=h: copy_text(h))
                em.addSeparator()
                for h in e["hosts"][:8]:
                    em.addAction(tr("menu.open_host", h=h),
                                 lambda h=h: QDesktopServices.openUrl(QUrl(f"http://{h}")))
                em.addSeparator()
                self.copy_menu(em, e, tr("menu.copy_cmd_sub"))
        m.addSeparator()
        m.addAction(tr("menu.settings"), self.open_settings)
        m.addAction(tr("menu.check_updates"), lambda: self.updates.check(manual=True))
        m.addAction(tr("menu.about"), self.about)
        m.addAction(tr("menu.quit"), QApplication.quit)

    def copy_menu(self, parent, entry, title):
        """Add a submenu with the command templates rendered for this entry."""
        sub = parent.addMenu(title)
        for t in templates(self.cfg):
            cmd = render(t["cmd"], ip=entry["ip"], host=entry["hosts"][0], tun=self.ip,
                         port=self.cfg["listener_port"])
            if cmd is None:
                sub.addAction(t["name"] + tr("menu.needs_vpn")).setEnabled(False)
            else:
                sub.addAction(t["name"], lambda cmd=cmd: copy_text(cmd))
        return sub

    # ---- VPN
    def connect_vpn(self, path, auto=False):
        """auto=True: automatic reconnect attempt - no start() (keeps the attempt
        counter), no dialogs; failures are only notified."""
        try:
            text = Path(path).read_text(errors="replace")
        except OSError as ex:
            if auto:
                self.notify("htb-tray", tr("vpn.cant_read", path=path, err=ex), warn=True)
            else:
                QMessageBox.critical(None, "htb-tray", tr("vpn.cant_read", path=path, err=ex))
            return
        args = ["vpn-start"]
        others = [] if auto else [p for p in openvpn_pids() if p != own_openvpn_pid()]
        if others:
            r = QMessageBox.question(
                None, "htb-tray", tr("vpn.others_running", n=len(others)),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                | QMessageBox.StandardButton.Cancel)
            if r == QMessageBox.StandardButton.Cancel:
                return
            if r == QMessageBox.StandardButton.Yes:
                args.append("--kill-others")
        ok, msg = run_helper(args, text)
        removed_note = ok and "(removed:" in msg
        msg = translate_helper(msg)
        if not ok:
            if auto:
                self.notify(tr("vpn.start_failed"), msg, warn=True)
            else:
                QMessageBox.critical(None, tr("vpn.start_failed"), msg)
            return
        if not auto:
            self.reconnector.start()
        self.cfg["recent"] = [path] + [p for p in self.cfg["recent"] if p != path][:9]
        self.connecting_until = time.time() + 30
        self.connecting_name = Path(path).stem
        self.notify("HTB VPN", tr("vpn.connecting_to", name=Path(path).name) +
                    (f"\n{msg}" if removed_note else ""))
        self.tick()

    def choose_ovpn(self):
        start = str(Path(self.cfg["recent"][0]).parent) if self.cfg["recent"] else str(Path.home())
        p, _ = QFileDialog.getOpenFileName(None, tr("vpn.choose_title"), start, tr("vpn.choose_filter"))
        if p:
            self.connect_vpn(p)

    def disconnect_vpn(self):
        args = ["vpn-stop"]
        if not own_openvpn_pid() or own_openvpn_pid() not in openvpn_pids():
            args.append("--all")  # manually started connection -> stop all
        self.reconnector.stop()
        ok, msg = run_helper(args)
        self.connecting_until = 0
        if not ok:
            QMessageBox.critical(None, "htb-tray", translate_helper(msg))
        self.tick()

    def copy_tun_ip(self):
        if self.ip:
            copy_text(self.ip)
            self.notify(tr("tray.ip_copied"), self.ip)
        else:
            self.notify("htb-tray", tr("tray.no_vpn"), warn=True)

    # ---- windows
    def show_window(self):
        if not self.window:
            self.window = HostsWindow(self)
        self.window.open()

    def open_settings(self, first_run=False):
        if self.settings and self.settings.isVisible():
            self.settings.raise_()
            self.settings.activateWindow()
            return self.settings
        self.settings = SettingsDialog(self, first_run=first_run is True)
        self.settings.show()
        self.settings.raise_()
        return self.settings

    def about(self):
        QMessageBox.about(None, tr("menu.about"),
                          tr("about.text", version=__version__, url=f"https://github.com/{updater.REPO}"))

    def show_tools(self, group=0):
        if not self.tools or not self.tools.isVisible():
            self.tools = ToolsDialog(self.cfg["listener_port"])
        self.tools.display(group)

    def show_log(self):
        if not self.logwin:
            self.logwin = LogWindow()
        self.logwin.show()
        self.logwin.raise_()
        self.logwin.reload()

    def quick_add(self):
        if self.quick and self.quick.isVisible():
            self.quick.raise_()
            self.quick.activateWindow()
            return
        self.quick = QuickAdd(self)
        self.quick.show()
        self.quick.raise_()
        self.quick.activateWindow()

    def on_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger,
                      QSystemTrayIcon.ActivationReason.DoubleClick):
            if self.window and self.window.isVisible() and self.window.isActiveWindow():
                self.window.hide()
            else:
                self.show_window()
        elif reason == QSystemTrayIcon.ActivationReason.MiddleClick:
            self.quick_add()

    def handle(self, cmd):
        if cmd == "add":
            self.quick_add()
        elif cmd == "hosts":
            self.show_window()
