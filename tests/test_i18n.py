import string

import pytest

from htb_tray import i18n


@pytest.fixture(autouse=True)
def _restore_lang():
    old = i18n.current_language()
    yield
    i18n.set_language(old)


def test_tables_have_same_keys():
    assert set(i18n.STRINGS["en"]) == set(i18n.STRINGS["de"])


def test_placeholders_match():
    def f(s):
        return {n for _, n, _, _ in string.Formatter().parse(s) if n}
    for k, en in i18n.STRINGS["en"].items():
        assert f(en) == f(i18n.STRINGS["de"][k]), k


def test_resolve_language():
    assert i18n.resolve_language("auto", {"LANG": "de_DE.UTF-8"}) == "de"
    assert i18n.resolve_language("auto", {"LC_ALL": "en_US.UTF-8", "LANG": "de_DE"}) == "en"
    assert i18n.resolve_language("auto", {}) == "en"
    assert i18n.resolve_language("de", {"LANG": "en_US"}) == "de"


def test_tr_formats_and_falls_back():
    i18n.set_language("de")
    assert i18n.tr("cli.no_vpn") == "Keine VPN-Verbindung"
    assert i18n.tr("hosts.invalid_host", h="x!") == "Ungültiger Hostname: x!"
    assert i18n.tr("does.not.exist") == "does.not.exist"
    i18n.set_language("en")
    assert i18n.tr("cli.no_vpn") == "No VPN connection"


def test_translate_helper(monkeypatch):
    monkeypatch.setitem(i18n.HELPER_DE, "Done", "Fertig")
    monkeypatch.setitem(i18n.HELPER_DE, "Failed: ", "Fehlgeschlagen: ")
    i18n.set_language("en")
    assert i18n.translate_helper("Done") == "Done"
    i18n.set_language("de")
    assert i18n.translate_helper("Done") == "Fertig"
    assert i18n.translate_helper("Failed: boom") == "Fehlgeschlagen: boom"
    assert i18n.translate_helper("Other") == "Other"
