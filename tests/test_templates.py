from htb_tray.core import Config
from htb_tray.templates import DEFAULT_TEMPLATES, render, templates


def test_render_all_placeholders():
    assert render("{ip} {host} {tun}:{port}", ip="192.0.2.5", host="box.htb",
                  tun="198.51.100.7", port=4444) == "192.0.2.5 box.htb 198.51.100.7:4444"


def test_render_needs_tun():
    assert render("{tun}", ip="1", host="h", tun=None, port=1) is None


def test_render_keeps_foreign_braces():
    cmd = "awk '{print $1}' ${HOME} {unknown} {ip}"
    out = render(cmd, ip="203.0.113.4", host="h", tun=None, port=1)
    assert out == "awk '{print $1}' ${HOME} {unknown} 203.0.113.4"


def test_templates_default_and_custom():
    cfg = Config()
    assert templates(cfg) == DEFAULT_TEMPLATES
    cfg["templates"] = [{"name": "x", "cmd": "y"}]
    assert templates(cfg) == [{"name": "x", "cmd": "y"}]


def test_templates_ignores_malformed_entries():
    cfg = {"templates": [{"name": "x"}, 7, {"name": "ok", "cmd": "c"}]}
    assert templates(cfg) == [{"name": "ok", "cmd": "c"}]
    assert templates({"templates": [{"name": "x"}]}) == DEFAULT_TEMPLATES
