import pytest

pytest.importorskip("PyQt6")
from PyQt6.QtWidgets import QApplication  # noqa: E402

from htb_tray import desktop, privileged  # noqa: E402
from htb_tray.gui import settings as settings_mod  # noqa: E402
from htb_tray.gui.settings import SettingsDialog  # noqa: E402
from htb_tray.gui.tray import Tray  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def tray(app, monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.setattr(privileged, "helper_path", lambda: None)
    monkeypatch.setattr(desktop, "shortcut_status", lambda run=None: "unsupported")
    t = Tray()
    t.timer.stop()
    return t


def test_first_run_cancel_sets_setup_done(tray):
    assert not tray.cfg["setup_done"]
    d = SettingsDialog(tray, first_run=True)
    d.reject()
    assert tray.cfg["setup_done"]


def test_regular_cancel_changes_nothing(tray):
    d = SettingsDialog(tray)
    d.cb_suffix.setChecked(False)
    d.reject()
    assert tray.cfg["htb_suffix"] is True and not tray.cfg["setup_done"]


def test_accept_saves(tray):
    d = SettingsDialog(tray)
    d.cb_suffix.setChecked(False)
    d.port.setValue(9001)
    d.cb_auto.setChecked(True)
    d.table.setRowCount(0)
    d.add_row("mine", "echo {ip}")
    d.accept()
    assert tray.cfg["htb_suffix"] is False
    assert tray.cfg["listener_port"] == 9001
    assert tray.cfg["templates"] == [{"name": "mine", "cmd": "echo {ip}"}]
    assert tray.cfg["setup_done"] and desktop.autostart_enabled()


def test_default_templates_stored_as_none(tray):
    d = SettingsDialog(tray)
    d.accept()
    assert tray.cfg["templates"] is None


def test_auto_reconnect_needs_passwordless(tray, monkeypatch):
    assert not SettingsDialog(tray).cb_recon.isEnabled()


def test_set_passwordless_without_helper(tray):
    ok, _msg = settings_mod.set_passwordless(True)
    assert not ok


def test_copy_menu_disables_tun_templates_without_vpn(tray):
    tray.ip = None
    tray.store.entries = [{"ip": "192.0.2.5", "hosts": ["box.htb"], "note": "", "enabled": True}]
    tray.cfg["last_ip"] = "192.0.2.5"
    tray.rebuild_menu(force=True)
    top = next(a for a in tray.menu.actions() if a.text().startswith("Copy command (box.htb)"))
    acts = {a.text(): a for a in top.menu().actions()}
    assert acts["VPN (VPN?)"].isEnabled() is False
    assert acts["Hostname"].isEnabled() is True


def test_passwordless_hint_when_pending(tray, monkeypatch):
    monkeypatch.setattr(privileged, "helper_path", lambda: "/x")
    monkeypatch.setattr(privileged, "passwordless_configured", lambda: True)
    monkeypatch.setattr(privileged, "passwordless_active", lambda: False)
    d = SettingsDialog(tray)
    d.show()
    assert d.cb_pw.isChecked() and d.pw_hint.isVisible()
    monkeypatch.setattr(privileged, "passwordless_active", lambda: True)
    d2 = SettingsDialog(tray)
    d2.show()
    assert not d2.pw_hint.isVisible()


def test_passwordless_toggle_shows_relogin_note(tray, monkeypatch):
    shown = []
    monkeypatch.setattr(settings_mod.QMessageBox, "information", lambda *a: shown.append(a[2]))
    monkeypatch.setattr(settings_mod, "set_passwordless", lambda on: (True, "passwordless on"))
    monkeypatch.setattr(privileged, "helper_path", lambda: "/x")
    monkeypatch.setattr(privileged, "passwordless_configured", lambda: False)
    monkeypatch.setattr(privileged, "passwordless_active", lambda: False)
    d = SettingsDialog(tray)
    d.cb_pw.setChecked(True)
    d.accept()
    assert any("log out and back in" in m for m in shown)


def test_recurring_updates_follow_live_settings(tray, monkeypatch):
    checks = []
    monkeypatch.setattr(tray.updates, "check", lambda manual: checks.append(manual))
    tray.check_if_due()
    tray.cfg["setup_done"] = True
    tray.cfg["update_check"] = False
    tray.check_if_due()
    assert checks == []
    tray.cfg["update_check"] = True
    tray.update_timer.timeout.emit()
    assert checks == [False]
    import time
    tray.cfg["update_last_check"] = time.time()
    tray.update_timer.timeout.emit()
    assert checks == [False]


def test_splash_preference_persists(tray):
    dialog = SettingsDialog(tray)
    assert dialog.cb_splash.isChecked()
    dialog.cb_splash.setChecked(False)
    dialog.accept()
    assert not type(tray.cfg)()["show_splash"]


def test_tools_without_hosts_or_vpn(tray, monkeypatch):
    copied = []
    monkeypatch.setattr("htb_tray.gui.tools.copy_text", copied.append)
    tray.cfg["listener_port"] = 8123
    tray.cfg["templates"] = [{"name": "mine", "cmd": "{host}"}]
    tray.show_tools()
    tools = tray.tools
    assert tools.table.rowCount() == 9
    tools.search.setText("netcat ipv4")
    assert tools.table.rowCount() == 1
    tools.search.returnPressed.emit()
    assert copied == ["nc -nzv -w 2 127.0.0.1 8123"]
    tray.show_tools(1)
    assert tools.table.rowCount() == 5
    tools.port.setValue(8080)
    tools.table.cellClicked.emit(0, 1)
    assert copied[-1].endswith("8080 127.0.0.1")
    tools.search.setText("no match")
    tools.search.returnPressed.emit()
    assert len(copied) == 2
    assert tray.cfg["listener_port"] == 8123
    assert tray.cfg["templates"] == [{"name": "mine", "cmd": "{host}"}]
    tools.close()


def test_splash_closes_on_animation_end(app):
    from htb_tray.gui.splash import Splash
    splash = Splash()
    splash.show()
    assert splash.isVisible()
    splash.motion.setCurrentTime(splash.motion.duration())
    assert not splash.isVisible()
