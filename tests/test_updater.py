import json
from pathlib import Path

import pytest

from htb_tray import updater


def rel(tag, *, pre=False, draft=False, assets=True):
    v = tag.lstrip("v")
    base = f"https://github.com/{updater.REPO}/releases/download/{tag}"
    a = [{"name": name, "browser_download_url": f"{base}/{name}"}
         for name in (updater.deb_asset_name(v), updater.SUMS_NAME)] if assets else []
    return {"tag_name": tag, "prerelease": pre, "draft": draft, "body": "notes", "html_url": "https://x/h",
            "assets": a}


def test_parse_version():
    assert updater.parse_version("v1.2.10") == (1, 2, 10)
    assert updater.parse_version("1.0.0") == (1, 0, 0)
    assert updater.parse_version("v1.0") is None and updater.parse_version("nightly") is None
    assert updater.parse_version(None) is None


def test_pick_newest_stable():
    r = updater.pick_release([rel("v1.1.0"), rel("v1.2.0"), rel("v1.3.0", pre=True)], "1.0.0",
                             allow_prerelease=False, skip="")
    assert r.version == "1.2.0"
    assert r.deb_url.endswith("/v1.2.0/htb-tray_1.2.0_all.deb")
    assert r.sums_url.endswith("/v1.2.0/SHA256SUMS")


def test_pick_none_when_current():
    assert updater.pick_release([rel("v1.0.0")], "1.0.0", allow_prerelease=False, skip="") is None


def test_pick_respects_skip_and_prerelease_flag():
    rs = [rel("v1.1.0"), rel("v1.2.0", pre=True)]
    assert updater.pick_release(rs, "1.0.0", allow_prerelease=False, skip="1.1.0") is None
    assert updater.pick_release(rs, "1.0.0", allow_prerelease=True, skip="").version == "1.2.0"


def test_pick_ignores_drafts():
    assert updater.pick_release([rel("v1.1.0", draft=True)], "1.0.0", allow_prerelease=True, skip="") is None


def test_pick_release_skips_release_without_assets():
    assert updater.pick_release([rel("v2.0.0", assets=False), rel("v1.1.0")], "1.0.0",
                                allow_prerelease=False, skip="").version == "1.1.0"


def test_pick_rejects_non_https_urls():
    r = rel("v1.1.0")
    r["assets"][0]["browser_download_url"] = "http://x/u1"
    assert updater.pick_release([r], "1.0.0", allow_prerelease=False, skip="") is None


def test_pick_never_raises_on_malformed():
    bad = [{"tag_name": None}, {"tag_name": 5}, {}, "str", None, 7,
           {**rel("v1.5.0"), "assets": "nope"},
           {**rel("v1.6.0"), "assets": [None, 3, {"name": None}]},
           {**rel("v1.7.0"), "body": None, "html_url": None}]
    r = updater.pick_release(bad + [rel("v1.1.0")], "1.0.0", allow_prerelease=False, skip="")
    assert r.version == "1.7.0"
    assert updater.pick_release("garbage", "1.0.0", allow_prerelease=False, skip="") is None
    assert updater.pick_release([{"tag_name": None}], "1.0.0", allow_prerelease=False, skip="") is None


def test_parse_release_endpoints():
    stable = rel("v1.1.0")
    assert updater.parse_releases(json.dumps(stable).encode(), preview=False) == [stable]
    assert updater.parse_releases(b'[1, {"a": 1}]', preview=True) == [{"a": 1}]
    assert updater.parse_releases(b"[]", preview=True) == []
    for bad in (b"<html>", b"[]", b'{"message":"rate limit"}', b'{"tag_name":"v1"}'):
        with pytest.raises(ValueError):
            updater.parse_releases(bad, preview=False)


def test_verify_sha256(tmp_path):
    f = tmp_path / "htb-tray_1.1.0_all.deb"
    f.write_bytes(b"abc")
    good = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad  htb-tray_1.1.0_all.deb\n"
    assert updater.verify_sha256(f, good, f.name)
    assert not updater.verify_sha256(f, good.replace("ba78", "0000"), f.name)
    assert not updater.verify_sha256(f, "", f.name)
    assert not updater.verify_sha256(tmp_path / "missing", good, f.name)


def test_should_auto_check():
    assert updater.should_auto_check({"update_check": True, "update_last_check": 0.0}, 7 * 3600)
    assert not updater.should_auto_check({"update_check": True, "update_last_check": 3600.0}, 7 * 3600 - 1)
    assert not updater.should_auto_check({"update_check": False, "update_last_check": 0.0}, 10**9)


def test_install_command_uses_pkexec(tmp_path):
    cmd = updater.install_command(tmp_path / "a.deb")
    assert cmd[:4] == ["pkexec", "apt-get", "install", "-y"]
    assert "Dpkg::Options::=--force-confdef" in cmd and "Dpkg::Options::=--force-confold" in cmd
    assert cmd[-1] == str((tmp_path / "a.deb").resolve()) and Path(cmd[-1]).is_absolute()


def test_misc():
    assert updater.deb_asset_name("1.2.3") == "htb-tray_1.2.3_all.deb"
    assert updater.allow_prerelease_env({"HTB_TRAY_UPDATE_PRERELEASE": "1"})
    assert not updater.allow_prerelease_env({})


def test_verify_sha256_binary_marker_and_asc_line(tmp_path):
    f = tmp_path / "htb-tray_1.1.0_all.deb"
    f.write_bytes(b"abc")
    h = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert updater.verify_sha256(f, f"{h} *htb-tray_1.1.0_all.deb" + chr(10), f.name)
    sums = f"{'0' * 64}  htb-tray_1.1.0_all.deb.asc" + chr(10) + f"{h}  htb-tray_1.1.0_all.deb" + chr(10)
    assert updater.verify_sha256(f, sums, f.name)


def test_checker_guards_against_concurrent_checks():
    from htb_tray.gui.update_dialog import UpdateChecker

    class Nam:
        n = 0

        def get(self, _req):
            Nam.n += 1
            raise AssertionError("must not start a request")

    class Dlg:
        raised = 0

        def isVisible(self):
            return True

        def raise_(self):
            Dlg.raised += 1

        def activateWindow(self):
            pass

    c = UpdateChecker.__new__(UpdateChecker)
    c.nam, c.reply, c.dialog = Nam(), object(), None
    c.check(manual=True)  # in flight -> ignored
    c.reply, c.dialog = None, Dlg()
    c.check(manual=False)  # dialog open -> raised, no request
    assert Nam.n == 0 and Dlg.raised == 1


def test_other_sources_and_ambiguous_checksums_are_rejected(tmp_path):
    for replacement in ["https://example.org", "https://github.com/other/project"]:
        r = rel("v1.2.0")
        r["assets"][0]["browser_download_url"] = replacement + "/htb-tray_1.2.0_all.deb"
        assert updater.pick_release([r], "1.0.0", allow_prerelease=False, skip="") is None
    r = rel("v1.2.0")
    r["assets"].append(r["assets"][0])
    assert updater.pick_release([r], "1.0.0", allow_prerelease=False, skip="") is None
    f = tmp_path / "package.deb"
    f.write_bytes(b"abc")
    line = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad  package.deb\n"
    assert not updater.verify_sha256(f, line * 2, f.name)


def test_stable_update_from_legacy_package_and_manual_skip_override(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import Mock

    from htb_tray.gui import update_dialog as ui

    monkeypatch.setattr(ui, "__version__", "0.9.1")
    dialog = Mock()
    monkeypatch.setattr(ui, "UpdateDialog", dialog)
    cfg = {"update_check": True, "update_skip": "1.1.0"}
    checker = ui.UpdateChecker.__new__(ui.UpdateChecker)
    checker.tray = SimpleNamespace(cfg=cfg, notify=Mock())
    checker.preview = False
    reply = Mock()
    reply.error.return_value = ui.QNetworkReply.NetworkError.NoError
    reply.readAll.return_value = json.dumps(rel("v1.1.0")).encode()
    checker._done(reply, manual=False)
    dialog.assert_not_called()
    checker._done(reply, manual=True)
    assert dialog.call_args.args[1].version == "1.1.0"
    assert cfg["update_last_check"] > 0
    warning = Mock()
    monkeypatch.setattr(ui.QMessageBox, "warning", warning)
    reply.readAll.return_value = json.dumps(rel("v1.1.0", assets=False)).encode()
    checker._done(reply, manual=True)
    warning.assert_called_once()


def test_stable_channel_rejects_preview_payload():
    with pytest.raises(ValueError):
        updater.parse_releases(b'[{"tag_name":"v1.2.3"}]', preview=False)


def test_update_rejects_untrusted_release_page():
    r = updater.pick_release([rel("v1.2.3")], "1.1.0", allow_prerelease=False, skip="")
    assert r.html_url == f"https://github.com/{updater.REPO}/releases/tag/v1.2.3"
