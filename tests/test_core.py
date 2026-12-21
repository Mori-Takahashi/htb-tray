import json
import re

from htb_tray import __version__, core


def test_parse_tokens_expands_subdomains():
    assert core.parse_tokens("192.0.2.5 box dev") == (["192.0.2.5"], ["box.htb", "dev.box.htb"], [])


def test_parse_tokens_url_and_port():
    assert core.parse_tokens("http://api.box.htb:8080/login") == ([], ["api.box.htb"], ["8080"])


def test_parse_tokens_base_from_existing():
    assert core.parse_tokens("admin 8443", base="box.htb")[1:] == (["admin.box.htb"], ["8443"])


def test_merge_note_ports_sorted_unique():
    assert core.merge_note("80,22", "22 443") == "22,80,443"


def test_read_hosts_splits_managed_block(tmp_path):
    p = tmp_path / "hosts"
    p.write_text(f"127.0.0.1 localhost\n{core.BEGIN}\n192.0.2.5\tbox.htb\t# 22\n"
                 f"#off 192.0.2.6\told.htb\n{core.END}\n")
    managed, outside = core.read_hosts(p)
    assert [e["enabled"] for e in managed] == [True, False]
    assert managed[0] == {"ip": "192.0.2.5", "hosts": ["box.htb"], "note": "22", "enabled": True}
    assert outside == ["127.0.0.1 localhost"]


def test_config_defaults_fill_missing_and_bad_types(tmp_path, monkeypatch):
    f = tmp_path / "config.json"
    f.write_text('{"recent": ["/x.ovpn"], "listener_port": "oops", "htb_suffix": false}')
    monkeypatch.setattr(core, "CONF_FILE", f)
    c = core.Config()
    assert c["recent"] == ["/x.ovpn"] and c["htb_suffix"] is False
    assert c["listener_port"] == 4444 and c["language"] == "auto" and c["update_check"] is True


def test_config_invalid_json_gives_defaults(tmp_path, monkeypatch):
    f = tmp_path / "config.json"
    f.write_text("{nope")
    monkeypatch.setattr(core, "CONF_FILE", f)
    assert core.Config()["setup_done"] is False


def test_hostsstore_add_merges_into_existing_ip(tmp_path, monkeypatch):
    hosts = tmp_path / "hosts"
    hosts.write_text("127.0.0.1 localhost\n")
    monkeypatch.setattr(core, "HOSTS_FILE", hosts)

    def fake_helper(args, data):
        lines = [f"{e['ip']}\t{' '.join(e['hosts'])}" + (f"\t# {e['note']}" if e["note"] else "")
                 for e in json.loads(data)["entries"]]
        hosts.write_text("127.0.0.1 localhost\n" + "\n".join([core.BEGIN, *lines, core.END]) + "\n")
        return True, "ok"

    store = core.HostsStore(core.Config(), helper=fake_helper)
    assert store.add("192.0.2.5", "box")[0]
    ok, _msg, ip = store.add("192.0.2.5", "admin 8443")
    assert ok and ip == "192.0.2.5"
    assert store.entries == [{"ip": "192.0.2.5", "hosts": ["box.htb", "admin.box.htb"],
                              "note": "8443", "enabled": True}]


def test_version():
    # any release version X.Y.Z; the release workflow checks it matches the tag
    assert re.fullmatch(r"\d+\.\d+\.\d+", __version__)


def test_entry_matches():
    e = {"ip": "192.0.2.5", "hosts": ["box.htb", "dev.box.htb"], "note": "22,80", "enabled": True}
    assert core.entry_matches(e, "DEV") and core.entry_matches(e, "2.5") and core.entry_matches(e, "80")
    assert not core.entry_matches(e, "nope") and core.entry_matches(e, "")


def test_format_duration():
    assert core.format_duration(59) == "0 min" and core.format_duration(720) == "12 min"
    assert core.format_duration(6120) == "1:42 h"


def test_connection_info(tmp_path):
    pidf = tmp_path / "pid"
    assert core.connection_info({"recent": []}, pidf) == (None, None)
    pidf.write_text("1")
    prof, start = core.connection_info({"recent": ["/x/EU-VIP-3.ovpn"]}, pidf)
    assert prof == "EU-VIP-3" and start == pidf.stat().st_mtime


def test_reconnector_waits_while_openvpn_alive():
    r = core.Reconnector()
    r.start()
    assert r.tick(0, pid_alive=True, connected=False) == "none"


def test_reconnector_three_attempts_then_give_up():
    r = core.Reconnector()
    r.start()
    t = 0
    seen = []
    for _ in range(200):
        t += 1
        a = r.tick(t, pid_alive=False, connected=False)
        if a != "none":
            seen.append((a, t))
    assert [a for a, _ in seen] == ["reconnect", "reconnect", "reconnect", "give_up"]
    assert seen[0][1] == 6  # scheduled at t=1, +5


def test_reconnector_user_stop_disarms():
    r = core.Reconnector()
    r.start()
    r.stop()
    assert all(r.tick(t, False, False) == "none" for t in range(100))


def test_reconnector_resets_after_success():
    r = core.Reconnector()
    r.start()
    r.tick(0, False, False)
    assert r.tick(5, False, False) == "reconnect"
    r.tick(6, True, True)
    r.tick(7, False, False)
    assert r.tick(12, False, False) == "reconnect"  # delay back to 5 s


def test_config_drops_malformed_list_elements(tmp_path, monkeypatch):
    f = tmp_path / "config.json"
    f.write_text(json.dumps({
        "recent": ["/a.ovpn", 5, None, ["x"]],
        "templates": [{"name": "ok", "cmd": "echo"}, {"name": "x"}, "str", {"name": 1, "cmd": "c"},
                      {"name": "", "cmd": "c"}, {"name": "n", "cmd": "  "}]}))
    monkeypatch.setattr(core, "CONF_FILE", f)
    c = core.Config()
    assert c["recent"] == ["/a.ovpn"]
    assert c["templates"] == [{"name": "ok", "cmd": "echo"}]
    core.find_ovpn(c)  # must not raise


def test_config_all_templates_bad_means_defaults(tmp_path, monkeypatch):
    f = tmp_path / "config.json"
    f.write_text(json.dumps({"templates": [{"name": "x"}, 3]}))
    monkeypatch.setattr(core, "CONF_FILE", f)
    assert core.Config()["templates"] is None


def test_find_ovpn_skips_vanished_files(tmp_path, monkeypatch):
    good = tmp_path / "a.ovpn"
    good.write_text("x")
    gone = tmp_path / "b.ovpn"
    gone.write_text("x")
    monkeypatch.setattr(core.Path, "home", staticmethod(lambda: tmp_path))
    orig = core.Path.stat

    def stat(self, *a, **kw):
        if self.name == "b.ovpn":
            raise FileNotFoundError(self)
        return orig(self, *a, **kw)
    monkeypatch.setattr(core.Path, "stat", stat)
    assert core.find_ovpn({"recent": []}) == [str(good.resolve())]


def test_config_private_and_preserves_existing_values():
    cfg = core.Config()
    cfg["recent"] = ["profile.ovpn"]
    cfg["update_skip"] = "2.0.0"
    assert core.CONF_FILE.stat().st_mode & 0o777 == 0o600
    assert core.Config()["recent"] == ["profile.ovpn"]


def test_vpn_status_prefers_usable_tunnel_address(monkeypatch):
    def interface(name, state, *ips):
        return {"ifname": name, "operstate": state,
                "addr_info": [{"family": "inet", "local": ip} for ip in ips]}

    links = [interface("eth0", "UP", "192.0.2.1"),
             interface("tun0", "DOWN", "192.0.2.2"),
             interface("tap0", "UP", None, "invalid", "127.0.0.1"),
             interface("tun1", "UNKNOWN", "198.51.100.8")]

    def read(*args, **kwargs):
        return core.subprocess.CompletedProcess(args, 0, stdout=json.dumps(links))

    monkeypatch.setattr(core.subprocess, "run", read)
    assert core.vpn_status() == ("tun1", "198.51.100.8")
    links.pop()
    assert core.vpn_status() == (None, None)
