import importlib.machinery
import importlib.util
import os
from pathlib import Path

import pytest

HELPER = Path(__file__).resolve().parent.parent / "helper" / "htb-tray-helper"


@pytest.fixture
def path_before_import():
    return os.environ["PATH"]


@pytest.fixture
def helper(path_before_import):
    loader = importlib.machinery.SourceFileLoader("helper", str(HELPER))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader("helper", loader))
    loader.exec_module(mod)
    return mod


def test_sanitize_drops_scripts(helper):
    conf, dropped = helper.sanitize_ovpn("client\nremote 203.0.113.4 1337\nup /tmp/x.sh\n<ca>\nAAAA\n</ca>\n")
    assert "up" in dropped and "remote 203.0.113.4 1337" in conf and "<ca>" in conf


def test_sanitize_requires_remote(helper):
    with pytest.raises(SystemExit):
        helper.sanitize_ovpn("client\n")


def test_strip_outside_keeps_localhost(helper):
    lines = ["127.0.0.1 localhost box.htb", "192.0.2.1 box.htb other"]
    out, n = helper.strip_outside(lines, {"box.htb", "localhost"})
    assert out == ["127.0.0.1 localhost box.htb", "192.0.2.1\tother"] and n == 1


def test_split_block_damaged(helper):
    with pytest.raises(SystemExit):
        helper.split_block(f"{helper.END}\n{helper.BEGIN}\n")


def test_caller_uid(helper):
    assert helper.caller_uid({"PKEXEC_UID": "1000", "SUDO_UID": "1001"}) == 1001
    assert helper.caller_uid({"PKEXEC_UID": "1000"}) == 1000
    assert helper.caller_uid({"SUDO_UID": "1001"}) == 1001
    for env in ({}, {"SUDO_UID": "0"}, {"PKEXEC_UID": "x"}, {"PKEXEC_UID": "1000", "SUDO_UID": "x"},
                {"PKEXEC_UID": "1000", "SUDO_UID": "0"}):
        with pytest.raises(SystemExit):
            helper.caller_uid(env)


def test_import_has_no_side_effects(helper, path_before_import):
    assert os.environ["PATH"] == path_before_import


def test_helper_messages_translate(helper, capsys):
    from htb_tray import i18n
    with pytest.raises(SystemExit):
        helper.sanitize_ovpn("client\n")
    msg = capsys.readouterr().err.strip()
    i18n.set_language("de")
    try:
        assert i18n.translate_helper(msg) == "Keine 'remote'-Zeile in der .ovpn-Datei"
        assert i18n.translate_helper("Invalid IP, entry 3: 'x'") == "Ungültige IP, Eintrag 3: 'x'"
        assert i18n.translate_helper("Entries saved: 2\nExternal lines cleaned: 1") == \
            "Einträge gespeichert: 2\nExterne Zeilen bereinigt: 1"
        assert i18n.translate_helper("started (removed: up)") == "gestartet (entfernt: up)"
    finally:
        i18n.set_language("en")
