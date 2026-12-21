import pytest

pytest.importorskip("PyQt6")
from htb_tray import core  # noqa: E402
from htb_tray.gui import tray as tray_mod  # noqa: E402


class FakeTray:
    """Minimal stand-in so Tray.connect_vpn / auto_reconnect run without Qt widgets."""
    connect_vpn = tray_mod.Tray.connect_vpn
    auto_reconnect = tray_mod.Tray.auto_reconnect

    def __init__(self, ovpn):
        self.cfg = {"auto_reconnect": True, "recent": [str(ovpn)]}
        self.reconnector = core.Reconnector()
        self.notes = []
        self.connecting_until = 0
        self.connecting_name = ""

    def notify(self, title, text, warn=False):
        self.notes.append((title, text))

    def tick(self):
        pass


def test_auto_attempts_never_reset_counter_and_give_up(tmp_path, monkeypatch):
    ovpn = tmp_path / "a.ovpn"
    ovpn.write_text("client\n")
    t = FakeTray(ovpn)
    clock = [0.0]
    monkeypatch.setattr(tray_mod.time, "time", lambda: clock[0])
    monkeypatch.setattr(tray_mod, "passwordless_active", lambda: True)
    monkeypatch.setattr(tray_mod, "own_openvpn_pid", lambda: None)
    monkeypatch.setattr(tray_mod, "openvpn_pids", lambda: [999])  # others running: must not ask
    monkeypatch.setattr(tray_mod, "run_helper", lambda *a, **k: (False, "boom"))
    monkeypatch.setattr(tray_mod.QMessageBox, "question",
                        lambda *a, **k: pytest.fail("dialog in auto mode"))
    monkeypatch.setattr(tray_mod.QMessageBox, "critical",
                        lambda *a, **k: pytest.fail("dialog in auto mode"))
    t.reconnector.start()
    for _ in range(200):
        clock[0] += 1
        t.auto_reconnect(False)
    tries = [n for n in t.notes if n[1].startswith(tray_mod.tr("vpn.reconnect_try", n=1)[:12])]
    assert len(tries) == 3
    assert t.notes[-1][1] == tray_mod.tr("vpn.reconnect_giveup")
    assert not t.reconnector.armed
