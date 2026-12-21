import importlib.machinery
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("PyQt6")
from PyQt6.QtCore import QMimeData, QUrl  # noqa: E402
from PyQt6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from htb_tray import core  # noqa: E402
from htb_tray.gui.hosts_window import HostsWindow  # noqa: E402

HELPER = Path(__file__).resolve().parent.parent / "helper" / "htb-tray-helper"
START = "127.0.0.1\tlocalhost\n"


@pytest.fixture
def win(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])  # noqa: F841
    loader = importlib.machinery.SourceFileLoader("helper_mod", str(HELPER))
    helper = importlib.util.module_from_spec(importlib.util.spec_from_loader("helper_mod", loader))
    loader.exec_module(helper)
    hosts = tmp_path / "hosts"
    block = "".join(f"192.0.2.{i}\t{n}.htb\n" for i, n in ((1, "a"), (2, "b"), (3, "c")))
    hosts.write_text(f"{START}\n{core.BEGIN}\n{block}{core.END}\n")
    monkeypatch.setattr(core, "HOSTS_FILE", hosts)
    monkeypatch.setattr("htb_tray.gui.hosts_window.HOSTS_FILE", hosts)

    def fake_helper(args, payload):
        data = json.loads(payload)
        before, after = helper.split_block(hosts.read_text())
        lines = []
        for e in data["entries"]:
            ln = f"{e['ip']}\t{' '.join(e['hosts'])}"
            if e.get("note"):
                ln += f"\t# {e['note']}"
            lines.append(ln if e.get("enabled", True) else "#off " + ln)
        hosts.write_text("\n".join(before) + f"\n\n{core.BEGIN}\n" + "".join(x + "\n" for x in lines)
                         + core.END + "\n" + "".join(x + "\n" for x in after))
        return True, "ok"

    cfg = core.Config()
    tray = SimpleNamespace(cfg=cfg, store=core.HostsStore(cfg, helper=fake_helper), ip=None,
                           iface=None, connecting_until=0, connected=[], copy_tun_ip=lambda: None,
                           has_tray=False,
                           connect_vpn=lambda p: tray.connected.append(p))
    w = HostsWindow(tray)
    w.tray = tray
    yield w
    w.close()


def test_delete_with_filter_hits_visible_row(win):
    win.filter.setText("c.htb")
    win.table.selectRow(2)
    win.delete_selected()
    assert [e["ip"] for e in win.store.entries] == ["192.0.2.1", "192.0.2.2"]


def test_delete_ignores_hidden_rows(win):
    win.filter.setText("c.htb")
    win.table.selectAll()
    win.delete_selected()
    assert [e["ip"] for e in win.store.entries] == ["192.0.2.1", "192.0.2.2"]


def test_undo_restores(win):
    win.table.selectRow(0)
    win.delete_selected()
    assert len(win.store.entries) == 2 and not win.b_undo.isHidden()
    win.undo()
    assert len(win.store.entries) == 3 and win.b_undo.isHidden()


def test_undo_timeout_drops_snapshot(win):
    win.table.selectRow(0)
    win.delete_selected()
    win._undo_timer.timeout.emit()
    assert win.b_undo.isHidden() and win._undo is None
    win.undo()
    assert len(win.store.entries) == 2


def test_filter_hides_rows_and_refresh_reapplies(win):
    win.filter.setText("b.htb")
    assert [win.table.isRowHidden(r) for r in range(3)] == [True, False, True]
    win.refresh()
    assert [win.table.isRowHidden(r) for r in range(3)] == [True, False, True]


def test_drop_ovpn_connects(win):
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile("/tmp/lab.ovpn")])
    assert win._ovpn_paths(mime) == ["/tmp/lab.ovpn"]
    win.dropEvent(SimpleNamespace(mimeData=lambda: mime, acceptProposedAction=lambda: None))
    assert win.tray.connected == ["/tmp/lab.ovpn"]
    other = QMimeData()
    other.setUrls([QUrl.fromLocalFile("/tmp/x.txt")])
    assert win._ovpn_paths(other) == []


def test_vpn_label_connection_info(win, tmp_path, monkeypatch):
    pidf = tmp_path / "pid"
    pidf.write_text("1")
    monkeypatch.setattr(core, "VPN_PIDF", pidf)
    win.tray.cfg["recent"] = ["/x/EU-VIP-3.ovpn"]
    win.tray.ip, win.tray.iface = "198.51.100.7", "tun0"
    win.update_vpn()
    assert "tun0" in win.vpn_lbl.text() and "198.51.100.7" in win.vpn_lbl.text()
    assert "EU-VIP-3" in win.vpn_lbl.text() and "0 min" in win.vpn_lbl.text()


def test_undo_refused_after_quick_add(win):
    win.table.selectRow(0)
    win.delete_selected()
    win.ip.setText("192.0.2.9")
    win.hosts.setText("new.htb")
    win.quick_add()
    win.undo()
    assert "192.0.2.9" in [e["ip"] for e in win.store.entries]
    assert len(win.store.entries) == 3 and win.b_undo.isHidden()


def test_undo_refused_after_external_change(win):
    win.table.selectRow(0)
    win.delete_selected()
    path = core.HOSTS_FILE
    path.write_text(path.read_text().replace("c.htb", "zzz.htb"))
    win.store.load()
    win.store.notify()
    assert win.b_undo.isHidden() and win._undo is None
    win.undo()
    assert [e["hosts"] for e in win.store.entries] == [["b.htb"], ["zzz.htb"]]


def test_no_undo_after_import(win, monkeypatch):
    path = core.HOSTS_FILE
    path.write_text("192.0.2.50\tout.htb\n" + path.read_text())
    win.store.load()
    monkeypatch.setattr("htb_tray.gui.hosts_window.QMessageBox.question",
                        lambda *a, **k: QMessageBox.StandardButton.Yes)
    win.import_external()
    assert "192.0.2.50" in [e["ip"] for e in win.store.entries]
    assert win._undo is None and win.b_undo.isHidden()


def test_live_ip_copy_and_disconnect(win):
    copied = []
    win.tray.copy_tun_ip = lambda: copied.append(win.tray.ip)
    assert not win.b_copy.isEnabled()
    win.tray.ip, win.tray.iface = "198.51.100.21", "tun0"
    win.update_vpn()
    win.b_copy.click()
    assert copied == ["198.51.100.21"]
    win.tray.ip = None
    win.update_vpn()
    assert "198.51.100.21" not in win.vpn_lbl.text()
    assert not win.b_copy.isEnabled()
    win.copy_vpn()
    assert len(copied) == 1


def test_filter_counts_and_empty_state(win):
    win.table.selectRow(0)
    assert win.b_del.isEnabled()
    win.filter.setText("unmatched")
    assert win.count.text() == "0 / 3"
    assert not win.empty.isHidden() and not win.b_del.isEnabled()
    win.filter.setText("a.htb")
    assert win.count.text() == "1 / 3" and win.empty.isHidden()


def test_add_clears_filter_to_reveal_new_entry(win):
    win.filter.setText("a.htb")
    win.ip.setText("192.0.2.40")
    win.hosts.setText("delta")
    win.quick_add()
    assert not win.filter.text() and win.selected_rows() == [3]


def test_keyboard_shortcuts_from_host_input(win):
    from PyQt6.QtCore import Qt
    from PyQt6.QtTest import QTest

    groups = []
    win.tray.show_tools = lambda group=0: groups.append(group)
    win.open()
    QApplication.processEvents()
    QTest.keyClick(win.hosts, Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier)
    QTest.keyClick(win.hosts, Qt.Key.Key_N, Qt.KeyboardModifier.AltModifier)
    QTest.keyClick(win.hosts, Qt.Key.Key_C, Qt.KeyboardModifier.AltModifier)
    assert groups == [0, 1, 2]
