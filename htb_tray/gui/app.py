"""GUI entry point: single-instance handling, application setup, event loop."""
import sys
import tempfile
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QApplication

from .. import core, updater
from ..core import server_name
from ..i18n import tr
from . import theme
from .splash import Splash
from .tray import Tray
from .update_dialog import UpdateDialog


def run_gui(initial_cmd: str | None, selftest: bool = False) -> int:
    if selftest:  # never write the real config (the first-run dialog saves setup_done)
        with tempfile.TemporaryDirectory() as tmp:
            conf_dir = Path(tmp) / "htb-tray"
            saved = core.CONF_DIR, core.CONF_FILE
            core.CONF_DIR, core.CONF_FILE = conf_dir, conf_dir / "config.json"
            try:
                return _run_gui(initial_cmd, True)
            finally:
                core.CONF_DIR, core.CONF_FILE = saved
    return _run_gui(initial_cmd, False)


def _run_gui(initial_cmd: str | None, selftest: bool) -> int:
    name = server_name()
    if not selftest:
        # single instance: if one is running, just send the command
        sock = QLocalSocket()
        sock.connectToServer(name)
        if sock.waitForConnected(300):
            sock.write((initial_cmd or "hosts").encode())
            sock.flush()
            sock.waitForBytesWritten(500)
            sock.disconnectFromServer()
            return 0

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("htb-tray")
    app.setQuitOnLastWindowClosed(False)
    theme.apply(app)

    if not selftest and not initial_cmd and core.Config()["show_splash"]:
        splash = Splash()
        splash.show()
        app.processEvents()

    tray = Tray(auto_update=not selftest)

    server = None
    if not selftest:  # never touch the real instance's socket during a selftest
        server = QLocalServer()
        QLocalServer.removeServer(name)
        server.listen(name)

        def on_conn():
            c = server.nextPendingConnection()
            if c is None:
                return

            def read():
                tray.handle(bytes(c.readAll()).decode(errors="replace").strip())
                c.disconnectFromServer()
            c.readyRead.connect(read)

        server.newConnection.connect(on_conn)
        tray.before_restart = server.close

    if not selftest and not tray.cfg["setup_done"]:
        tray.open_settings(first_run=True)  # non-modal, the tray keeps working
    if not tray.has_tray:
        print(tr("app.no_tray"), file=sys.stderr)
        tray.show_window()
    elif initial_cmd:
        tray.handle(initial_cmd)
    if selftest:
        tray.show_window()
        tray.open_settings(first_run=True).close()  # show + reject; never exec()
        fake = updater.Release("9.9.9", "v9.9.9", "# Notes\n- item", "https://example.invalid/a.deb",
                               "https://example.invalid/SHA256SUMS", "https://example.invalid/r", False)
        dlg = UpdateDialog(tray, fake)  # no network
        dlg.show()
        dlg.close()
        QTimer.singleShot(500, app.quit)
    code = app.exec()
    if server:
        server.close()
    return 0 if selftest else code
