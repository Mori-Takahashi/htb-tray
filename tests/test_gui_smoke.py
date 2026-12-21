import pytest

pytest.importorskip("PyQt6")
from PyQt6.QtNetwork import QLocalServer, QLocalSocket  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from htb_tray.core import server_name  # noqa: E402
from htb_tray.gui.app import run_gui  # noqa: E402


def test_selftest_runs(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    assert run_gui(None, selftest=True) == 0


def test_selftest_leaves_running_instance_alone(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    app = QApplication.instance() or QApplication([])  # noqa: F841  (outlives run_gui)
    real = QLocalServer()
    assert real.listen(server_name())
    try:
        assert run_gui(None, selftest=True) == 0
        sock = QLocalSocket()
        sock.connectToServer(server_name())
        assert sock.waitForConnected(500)
        sock.disconnectFromServer()
    finally:
        real.close()


def test_selftest_does_not_touch_real_config(tmp_path, monkeypatch):
    from htb_tray import core
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    conf = core.CONF_FILE
    assert not conf.exists()
    assert run_gui(None, selftest=True) == 0
    assert not conf.exists() and not conf.parent.exists()
    assert core.CONF_FILE == conf
