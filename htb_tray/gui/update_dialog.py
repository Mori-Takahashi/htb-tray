"""Update check (GitHub API) and the in-app installer dialog."""
import os
import time
from pathlib import Path

from PyQt6.QtCore import QProcess, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QProgressDialog,
    QPushButton,
    QVBoxLayout,
)

from .. import __version__, desktop, updater
from ..i18n import tr

TIMEOUT_MS = 30000


def cache_dir() -> Path:
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "htb-tray"


def _request(url: str) -> QNetworkRequest:
    req = QNetworkRequest(QUrl(url))
    req.setRawHeader(b"User-Agent", f"htb-tray/{__version__}".encode())
    req.setRawHeader(b"Accept", b"application/vnd.github+json")
    req.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                     QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy)  # never https -> http
    req.setTransferTimeout(TIMEOUT_MS)
    return req


class UpdateChecker:
    def __init__(self, tray):
        self.tray = tray
        self.nam = QNetworkAccessManager()
        self.dialog = None
        self.reply = None

    def check(self, manual: bool):
        if self.dialog is not None and self.dialog.isVisible():
            self.dialog.raise_()
            self.dialog.activateWindow()
            return
        if self.reply is not None:  # a check is already in flight
            return
        self.preview = updater.allow_prerelease_env(os.environ)
        suffix = "?per_page=100" if self.preview else "/latest"
        self.reply = reply = self.nam.get(_request(updater.API_URL + suffix))
        reply.finished.connect(lambda: self._done(reply, manual))

    def _done(self, reply: QNetworkReply, manual: bool):
        cfg = self.tray.cfg
        ok = reply.error() == QNetworkReply.NetworkError.NoError
        body = bytes(reply.readAll()) if ok else b""
        err = reply.errorString()
        reply.deleteLater()
        self.reply = None
        if ok:
            try:
                releases = updater.parse_releases(body, preview=self.preview)
            except ValueError:
                ok, err = False, "unexpected GitHub response"
        if not ok:
            if manual:
                QMessageBox.warning(None, "htb-tray", tr("update.check_failed", err=err))
            return
        if not manual and not cfg["update_check"]:
            return
        rel = updater.pick_release(releases, __version__, allow_prerelease=self.preview, skip="")
        if not self.preview and rel is None:
            version = updater.parse_version(releases[0].get("tag_name"))
            if not version or version > updater.parse_version(__version__):
                if manual:
                    QMessageBox.warning(None, "htb-tray", tr("update.incomplete"))
                return
        cfg["update_last_check"] = time.time()
        if not manual and rel and cfg["update_skip"] == rel.version:
            return
        if rel is None:
            if manual:
                QMessageBox.information(None, "htb-tray", tr("update.up_to_date", version=__version__))
            return
        if not manual:
            self.tray.notify("htb-tray", tr("update.available", version=rel.version))
        self.dialog = UpdateDialog(self.tray, rel)
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()


class UpdateDialog(QDialog):
    def __init__(self, tray, release: updater.Release):
        super().__init__()
        self.tray, self.release = tray, release
        self.nam = QNetworkAccessManager(self)
        self.reply = None
        self.setWindowTitle(tr("update.title"))
        self.resize(520, 420)
        lay = QVBoxLayout(self)
        head = QLabel(tr("update.versions", current=__version__, new=release.version))
        f = head.font()
        f.setBold(True)
        head.setFont(f)
        lay.addWidget(head)
        notes = QPlainTextEdit()
        notes.setReadOnly(True)
        notes.setPlainText(release.notes)
        lay.addWidget(notes)
        row = QHBoxLayout()
        row.addStretch()
        skip = QPushButton(tr("update.skip"))
        skip.clicked.connect(self.skip)
        later = QPushButton(tr("update.later"))
        later.clicked.connect(self.reject)
        row.addWidget(skip)
        row.addWidget(later)
        if desktop.is_packaged():
            self.go = QPushButton(tr("update.install"))
            self.go.clicked.connect(self.install)
        else:
            self.go = QPushButton(tr("update.open_page"))
            self.go.clicked.connect(self.open_page)
        self.go.setDefault(True)
        row.addWidget(self.go)
        lay.addLayout(row)

    def skip(self):
        self.tray.cfg["update_skip"] = self.release.version
        self.reject()

    def open_page(self):
        QDesktopServices.openUrl(QUrl(self.release.html_url))
        self.accept()

    # ---- install flow: sums -> deb -> verify -> pkexec apt-get
    def install(self):
        self.setEnabled(False)
        self.progress = QProgressDialog(
            tr("update.downloading", version=self.release.version), "", 0, 100, self)
        self.progress.setCancelButton(None)
        self.progress.setMinimumDuration(0)
        self.progress.show()
        self._get(self.release.sums_url, self._got_sums)

    def _get(self, url, done):
        self.reply = r = self.nam.get(_request(url))
        r.downloadProgress.connect(self._progress)
        r.finished.connect(lambda: self._finished(r, done))

    def _progress(self, got, total):
        if total > 0:
            self.progress.setValue(int(got * 100 / total))

    def _finished(self, r, done):
        ok = r.error() == QNetworkReply.NetworkError.NoError
        data, err = (bytes(r.readAll()), "") if ok else (b"", r.errorString())
        r.deleteLater()
        if not ok:
            self._fail(tr("update.download_failed", err=err))
        else:
            done(data)

    def _got_sums(self, data):
        self.sums = data.decode(errors="replace")
        self._get(self.release.deb_url, self._got_deb)

    def _got_deb(self, data):
        self.progress.close()
        deb = cache_dir() / updater.deb_asset_name(self.release.version)  # never a server-supplied name
        try:
            deb.parent.mkdir(parents=True, exist_ok=True)
            deb.unlink(missing_ok=True)  # also removes a planted symlink (not followed)
            fd = os.open(deb, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as f:
                f.write(data)
        except OSError as ex:
            return self._fail(tr("update.download_failed", err=ex))
        self.deb = deb
        if not updater.verify_sha256(deb, self.sums, deb.name):
            return self._fail(tr("update.checksum_bad"))
        cmd = updater.install_command(deb)
        self.proc = QProcess(self)
        self.proc.finished.connect(self._installed)
        self.proc.errorOccurred.connect(self._proc_error)
        self.proc.start(cmd[0], cmd[1:])
        self.proc.closeWriteChannel()  # apt must never wait for input
        self.busy = QProgressDialog(tr("update.installing"), "", 0, 0, self)  # busy indicator
        self.busy.setCancelButton(None)
        self.busy.setMinimumDuration(0)
        self.busy.show()

    def _proc_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self._fail(tr("update.install_failed", err=self.proc.errorString()))

    def _installed(self, code, _status):
        self._cleanup()
        if getattr(self, "busy", None):
            self.busy.close()
        if code == 0:
            if self.tray.before_restart:
                self.tray.before_restart()  # release the single-instance socket first
            try:
                os.execv("/usr/bin/htb-tray", ["htb-tray"])
            except OSError as ex:
                self._fail(tr("update.install_failed", err=ex))
        elif code in (126, 127):
            self._fail(tr("update.auth_cancelled"))
        else:
            err = bytes(self.proc.readAllStandardError()).decode(errors="replace").strip()
            self._fail(tr("update.install_failed", err=err))

    def _cleanup(self):
        if getattr(self, "deb", None):
            try:
                self.deb.unlink(missing_ok=True)
            except OSError:
                pass
            self.deb = None

    def reject(self):
        if self.isEnabled():
            super().reject()

    def _fail(self, text):
        self._cleanup()
        for name in ("progress", "busy"):
            if getattr(self, name, None):
                getattr(self, name).close()
        self.setEnabled(True)
        QMessageBox.critical(self, "htb-tray", text)
