import subprocess
from pathlib import Path

from htb_tray import desktop


def fake_run(value, calls):
    """Fake subprocess.run for xfconf-query: records argv in `calls`.

    value=None means the property is missing (returncode 1, empty stdout).
    """
    def run(args, **kw):
        calls.append(list(args))
        if value is None:
            return subprocess.CompletedProcess(args, 1, stdout="", stderr="missing")
        return subprocess.CompletedProcess(args, 0, stdout=value + "\n", stderr="")
    return run


def have_xfconf(monkeypatch):
    monkeypatch.setattr(desktop.shutil, "which", lambda n: "/usr/bin/xfconf-query")


def test_shortcut_status_unsupported(monkeypatch):
    monkeypatch.setattr(desktop.shutil, "which", lambda n: None)
    assert desktop.shortcut_status() == "unsupported"


def test_shortcut_free_and_ours(monkeypatch):
    have_xfconf(monkeypatch)
    assert desktop.shortcut_status(run=fake_run(None, [])) == "free"
    assert desktop.shortcut_status(run=fake_run("/usr/bin/htb-tray add", [])) == "ours"


def test_shortcut_never_overwrites_foreign(monkeypatch):
    calls = []
    fake = fake_run(value="xfce4-screenshooter", calls=calls)
    have_xfconf(monkeypatch)
    assert desktop.shortcut_status(run=fake) == "taken"
    assert desktop.set_shortcut(True, run=fake) is False
    assert not any("-s" in c for c in calls)
    assert not any("-r" in c for c in calls)


def test_set_shortcut_creates_and_removes(monkeypatch):
    have_xfconf(monkeypatch)
    calls = []
    base = fake_run(None, calls)

    def run(args, **kw):  # property missing on query, writes succeed
        p = base(args, **kw)
        return subprocess.CompletedProcess(args, 0 if "-s" in args else p.returncode, "", "")
    assert desktop.set_shortcut(True, run=run) is True
    assert any("-s" in c and c[-1].endswith(" add") for c in calls)
    calls = []
    assert desktop.set_shortcut(False, run=fake_run("/usr/bin/htb-tray add", calls)) is True
    assert any("-r" in c for c in calls)
    calls = []
    assert desktop.set_shortcut(False, run=fake_run("something else", calls)) is False
    assert not any("-r" in c for c in calls)


def test_autostart_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    desktop.set_autostart(True)
    assert desktop.autostart_enabled()
    assert "Exec=" in (tmp_path / "autostart/htb-tray.desktop").read_text()
    desktop.set_autostart(False)
    assert not desktop.autostart_enabled()


def test_desktop_entry_autostart_flag():
    assert "X-GNOME-Autostart-enabled=true" in desktop.desktop_entry("x", True)
    assert "X-GNOME-Autostart-enabled" not in desktop.desktop_entry("x", False)
    assert "Exec=x\n" in desktop.desktop_entry("x", False)


def test_launch_command_dev():
    if not desktop.is_packaged():
        assert "-m htb_tray" in desktop.launch_command()


def test_migrate_legacy(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / ".config"))
    (tmp_path / ".local/bin").mkdir(parents=True)
    (tmp_path / ".local/bin/htb-tray").write_text("x")
    a = tmp_path / ".config/autostart"
    a.mkdir(parents=True)
    (a / "htb-tray.desktop").write_text(f"[Desktop Entry]\nExec={tmp_path}/.local/bin/htb-tray\n")
    calls = []
    fake = fake_run(value=f"{tmp_path}/.local/bin/htb-tray add", calls=calls)
    monkeypatch.setattr(desktop.shutil, "which", lambda n: "/usr/bin/xfconf-query")
    monkeypatch.setattr(desktop, "launch_command", lambda: "/usr/bin/htb-tray")
    (tmp_path / ".local/bin/htb-tray").write_text("#!/usr/bin/env python3\n# htb-tray - Tray-Tool\n")
    done, ok = desktop.migrate_legacy(tmp_path, run=fake)
    assert ok
    assert not (tmp_path / ".local/bin/htb-tray").exists()
    assert "Exec=/usr/bin/htb-tray" in (a / "htb-tray.desktop").read_text()
    assert any("/usr/bin/htb-tray add" in " ".join(c) for c in calls)
    assert len(done) == 3
    again = desktop.migrate_legacy(tmp_path, run=fake_run(value="/usr/bin/htb-tray add", calls=[]))
    assert again == ([], True)


def _legacy_home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / ".config"))
    monkeypatch.setattr(desktop.shutil, "which", lambda n: "/usr/bin/xfconf-query")
    monkeypatch.setattr(desktop, "launch_command", lambda: "/usr/bin/htb-tray")
    (tmp_path / ".local/bin").mkdir(parents=True)


def test_migrate_keeps_foreign_things(tmp_path, monkeypatch):
    _legacy_home(tmp_path, monkeypatch)
    shim = tmp_path / ".local/bin/htb-tray"
    shim.write_text("#!/bin/sh\nexec pipx run something\n")
    apps = tmp_path / ".local/share/applications"
    apps.mkdir(parents=True)
    (apps / "htb-tray.desktop").write_text("[Desktop Entry]\nExec=/opt/other/htb-tray\n")
    a = tmp_path / ".config/autostart"
    a.mkdir(parents=True)
    (a / "htb-tray.desktop").write_text("[Desktop Entry]\n# .local/bin/htb-tray\nExec=/usr/bin/htb-tray\n")
    calls = []
    done, ok = desktop.migrate_legacy(tmp_path, run=fake_run("xfce4-screenshooter", calls))
    assert (done, ok) == ([], True)
    assert shim.exists() and (apps / "htb-tray.desktop").exists()
    assert "# .local/bin/htb-tray" in (a / "htb-tray.desktop").read_text()
    assert not any("-s" in c or "-r" in c for c in calls)


def test_migrate_step_failure_reports_not_ok(tmp_path, monkeypatch):
    _legacy_home(tmp_path, monkeypatch)
    a = tmp_path / ".config/autostart"
    a.mkdir(parents=True)
    (a / "htb-tray.desktop").write_text(f"[Desktop Entry]\nExec={tmp_path}/.local/bin/htb-tray\n")

    def run(args, **kw):
        if "-s" in args:
            return subprocess.CompletedProcess(args, 1, stdout="", stderr="boom")
        return subprocess.CompletedProcess(args, 0, stdout=f"{tmp_path}/.local/bin/htb-tray add\n", stderr="")
    orig = Path.write_text

    def bad_write(self, *a, **kw):
        if self.name == "htb-tray.desktop":
            raise PermissionError("ro")
        return orig(self, *a, **kw)
    monkeypatch.setattr(Path, "write_text", bad_write)
    done, ok = desktop.migrate_legacy(tmp_path, run=run)
    assert done == [] and ok is False


def test_migrate_symlink_handling(tmp_path, monkeypatch):
    _legacy_home(tmp_path, monkeypatch)
    link = tmp_path / ".local/bin/htb-tray"
    foreign = tmp_path / "pipx-target"
    foreign.write_text("#!/bin/sh\nexec other\n")
    link.symlink_to(foreign)
    assert desktop.migrate_legacy(tmp_path, run=fake_run(None, [])) == ([], True)
    assert link.is_symlink() and foreign.exists()
    link.unlink()
    link.symlink_to(tmp_path / "missing")
    assert desktop.migrate_legacy(tmp_path, run=fake_run(None, [])) == ([], True)
    assert link.is_symlink()
    link.unlink()
    legacy = tmp_path / "legacy-target"
    legacy.write_text("#!/usr/bin/env python3\n# htb-tray - Tray-Tool\n")
    link.symlink_to(legacy)
    done, ok = desktop.migrate_legacy(tmp_path, run=fake_run(None, []))
    assert ok and len(done) == 1
    assert not link.is_symlink() and legacy.exists()
