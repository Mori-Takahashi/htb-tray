"""Qt-free core logic: config, /etc/hosts store, token parsing, VPN status."""
import copy
import ipaddress
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from . import privileged
from .i18n import tr

HOSTS_FILE = Path("/etc/hosts")
BEGIN = "# >>> htb-tray managed >>>"
END = "# <<< htb-tray managed <<<"
VPN_LOG = Path("/run/htb-tray/openvpn.log")
VPN_PIDF = Path("/run/htb-tray/openvpn.pid")
CONF_DIR = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "htb-tray"
CONF_FILE = CONF_DIR / "config.json"
OVPN_DIRS = ["", "Downloads", "Documents", "Desktop", "htb", "HTB", "vpn", "VPN", ".config/htb-tray"]
HOST_RE = re.compile(r"^[A-Za-z0-9_](?:[A-Za-z0-9_.-]{0,251}[A-Za-z0-9_])?$")


def server_name() -> str:
    return f"htb-tray-{os.getuid()}"


def _type_ok(default, value) -> bool:
    if default is None:  # None default (templates) accepts a list
        return isinstance(value, list)
    if isinstance(default, bool):
        return isinstance(value, bool)
    if isinstance(default, float):
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if isinstance(default, int):
        return isinstance(value, int) and not isinstance(value, bool)
    return isinstance(value, type(default))


def clean_templates(items) -> list[dict]:
    """Keep only well-formed template entries (dicts with non-empty string name and cmd)."""
    out = []
    for t in items or []:
        if (isinstance(t, dict) and isinstance(t.get("name"), str) and isinstance(t.get("cmd"), str)
                and t["name"].strip() and t["cmd"].strip()):
            out.append({"name": t["name"], "cmd": t["cmd"]})
    return out


class Config:
    DEFAULTS = {"recent": [], "last_ip": "", "htb_suffix": True, "setup_done": False,
                "language": "auto", "update_check": True, "update_last_check": 0.0,
                "update_skip": "", "auto_reconnect": False, "listener_port": 4444,
                "templates": None,  # None = use DEFAULT_TEMPLATES
                "legacy_migrated": False, "show_splash": True}

    def __init__(self):
        self.data = copy.deepcopy(self.DEFAULTS)
        try:
            loaded = json.loads(CONF_FILE.read_text())
        except (OSError, ValueError):
            loaded = None
        if isinstance(loaded, dict):
            for k, v in loaded.items():
                if k not in self.DEFAULTS or _type_ok(self.DEFAULTS[k], v):
                    self.data[k] = v
        self.data["recent"] = [p for p in self.data["recent"] if isinstance(p, str)]
        tpls = clean_templates(self.data["templates"])
        self.data["templates"] = tpls or None

    def save(self):
        try:
            CONF_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile("w", dir=CONF_DIR, delete=False) as tmp:
                try:
                    json.dump(self.data, tmp, indent=2)
                    tmp.close()
                    os.replace(tmp.name, CONF_FILE)
                finally:
                    Path(tmp.name).unlink(missing_ok=True)
        except OSError:
            pass

    def __getitem__(self, k):
        return self.data[k]

    def __setitem__(self, k, v):
        self.data[k] = v
        self.save()


def parse_line(line):
    s = line.strip()
    enabled = True
    if s.startswith("#off "):
        enabled, s = False, s[5:].strip()
    elif not s or s.startswith("#"):
        return None
    body, _, note = s.partition("#")
    toks = body.split()
    if len(toks) < 2:
        return None
    return {"ip": toks[0], "hosts": toks[1:], "note": note.strip(), "enabled": enabled}



def read_hosts(path: Path | None = None):
    try:
        lines = (HOSTS_FILE if path is None else path).read_text(errors="replace").splitlines()
    except OSError:
        return [], []
    managed, outside, inside = [], [], False
    for line in lines:
        if line.strip() == BEGIN:
            inside = True
        elif line.strip() == END:
            inside = False
        elif inside:
            e = parse_line(line)
            if e:
                managed.append(e)
        else:
            outside.append(line)
    return managed, outside


def parse_tokens(text, suffix=True, base=None):
    """'192.0.2.5 box dev http://api.box.htb:8080/ 443' -> (ips, hosts, ports).

    Namen ohne Punkt: der erste wird zu NAME.htb, weitere zu Subdomains davon
    (box dev -> box.htb dev.box.htb). base = Domain eines bestehenden Eintrags.
    """
    ips, raw, ports = [], [], []
    for tok in re.split(r"[\s,;]+", text.strip()):
        if not tok:
            continue
        if "://" in tok:
            tok = urlsplit(tok).netloc
        tok = tok.split("/")[0].rsplit("@", 1)[-1]
        m = re.fullmatch(r"([^:]+):(\d{1,5})", tok)
        if m:
            tok = m.group(1)
            ports.append(m.group(2))
        tok = tok.strip(".").lower()
        if not tok:
            continue
        if tok.isdigit():
            ports.append(tok)
            continue
        try:
            ips.append(str(ipaddress.ip_address(tok)))
            continue
        except ValueError:
            raw.append(tok)
    if base is None:
        base = next((t for t in raw if "." in t), None)
    if base:
        base = ".".join(base.split(".")[-2:])  # api.box.htb -> box.htb
    hosts = []
    for tok in raw:
        if suffix and "." not in tok:
            if base and tok == base.split(".")[0]:
                tok = base
            elif base:
                tok = f"{tok}.{base}"
            else:
                tok = base = tok + ".htb"
        if not HOST_RE.match(tok):
            raise ValueError(tr("hosts.invalid_host", h=tok))
        if tok not in hosts:
            hosts.append(tok)
    return ips, hosts, ports


def _tokens(s):
    return [t for t in re.split(r"[\s,;/]+", s) if t]


def norm_note(s):
    s = s.strip()
    t = _tokens(s)
    if t and all(x.isdigit() for x in t):
        return ",".join(str(x) for x in sorted({int(x) for x in t}))
    return s


def merge_note(old, new):
    old, new = norm_note(old), norm_note(new)
    if not new:
        return old
    if not old:
        return new
    o, n = _tokens(old), _tokens(new)
    if all(x.isdigit() for x in o + n):
        return norm_note(old + "," + new)
    return old if new in old else f"{old}, {new}"


class HostsStore:
    def __init__(self, cfg, helper=None):
        self.cfg = cfg
        self.helper = helper or privileged.run_helper
        self.entries, self.outside = [], []
        self.mtime = None
        self.listeners = []
        self.load()

    @staticmethod
    def _mtime():
        try:
            st = HOSTS_FILE.stat()
            return (st.st_mtime_ns, st.st_ino, st.st_size)
        except OSError:
            return None

    def load(self):
        self.entries, self.outside = read_hosts(HOSTS_FILE)
        self.mtime = self._mtime()

    def poll(self):
        if self._mtime() != self.mtime:
            self.load()
            self.notify()

    def notify(self):
        for cb in list(self.listeners):
            cb()

    def outside_entries(self):
        res = []
        for line in self.outside:
            e = parse_line(line)
            if e and e["enabled"]:
                res.append(e)
        return res

    def importable(self):
        """Fremde Zeilen, die nach HTB aussehen (10.x.x.x oder *.htb)."""
        res = []
        for e in self.outside_entries():
            try:
                ip = ipaddress.ip_address(e["ip"])
            except ValueError:
                continue
            if ip.is_loopback:
                continue
            if ip in ipaddress.ip_network("10.0.0.0/8") or any(
                    h.lower().endswith(".htb") for h in e["hosts"]):
                res.append(e)
        return res

    def save(self, entries, extra_remove=()):
        managed = {h.lower() for e in entries if e.get("enabled", True) for h in e["hosts"]}
        outside = {h.lower() for e in self.outside_entries() for h in e["hosts"]}
        remove = sorted((managed & outside) | {h.lower() for h in extra_remove})
        payload = json.dumps({"entries": entries, "remove_outside": remove})
        ok, msg = self.helper(["hosts-write"], payload)
        self.load()
        self.notify()
        return ok, msg

    def add(self, ip_text, hosts_text, note_text=""):
        """Fuegt hinzu bzw. merged. Liefert (ok, nachricht, ip)."""
        try:
            ips, hosts, ports = parse_tokens(f"{ip_text} {hosts_text}", self.cfg["htb_suffix"])
        except ValueError as ex:
            return False, str(ex), None
        if not ips:
            return False, tr("hosts.no_ip"), None
        if len(set(ips)) > 1:
            return False, tr("hosts.multi_ip"), None
        ip = ips[0]
        self.load()
        entries = copy.deepcopy(self.entries)
        existing = next((e for e in entries if e["ip"] == ip and e["hosts"]), None)
        if existing:  # "admin" zu bestehender IP -> admin.<domain der box>
            _, hosts, ports = parse_tokens(f"{ip_text} {hosts_text}", self.cfg["htb_suffix"],
                                           base=existing["hosts"][0])
        note = merge_note(note_text, ",".join(ports))
        moved = []
        for e in entries:
            if e["ip"] != ip:
                for h in hosts:
                    if h in e["hosts"]:
                        e["hosts"].remove(h)
                        moved.append(tr("hosts.moved_from", h=h, ip=e["ip"]))
        entries = [e for e in entries if e["hosts"]]
        target = next((e for e in entries if e["ip"] == ip), None)
        if target:
            new = [h for h in hosts if h not in target["hosts"]]
            target["hosts"] += new
            target["note"] = merge_note(target["note"], note)
            target["enabled"] = True
            msg = f"{ip}: " + (" ".join(f"+{h}" for h in new) if new else tr("hosts.updated"))
        else:
            if not hosts:
                return False, tr("hosts.no_hosts"), None
            entries.append({"ip": ip, "hosts": hosts, "note": note, "enabled": True})
            msg = f"{ip} -> {' '.join(hosts)}"
        if moved:
            msg += f"  | {tr('hosts.moved')}: " + ", ".join(moved)
        ok, hmsg = self.save(entries)
        return ok, (msg if ok else hmsg), ip


def entry_matches(entry, query):
    q = query.strip().lower()
    if not q:
        return True
    return any(q in str(x).lower() for x in [entry["ip"], *entry["hosts"], entry.get("note", "")])


def connection_info(cfg, pidfile=None):
    """-> (profile name or None, connection start timestamp or None)."""
    recent = cfg["recent"]
    profile = Path(recent[0]).stem if recent else None
    try:
        start = (pidfile or VPN_PIDF).stat().st_mtime
    except OSError:
        start = None
    return profile, start


def format_duration(seconds):
    m = int(seconds // 60)
    if seconds < 3600:
        return f"{m} min"
    return f"{m // 60}:{m % 60:02d} h"


def vpn_status():
    try:
        out = subprocess.run(["ip", "-j", "-4", "addr", "show"], capture_output=True,
                             text=True, timeout=3).stdout
        for iface in json.loads(out or "[]"):
            name = iface.get("ifname", "")
            if not name.startswith(("tun", "tap")) or iface.get("operstate") == "DOWN":
                continue
            for addr in iface.get("addr_info", []):
                if addr.get("family") != "inet":
                    continue
                try:
                    ip = ipaddress.IPv4Address(addr.get("local"))
                except ValueError:
                    continue
                if not (ip.is_loopback or ip.is_unspecified or ip.is_link_local):
                    return name, str(ip)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    return None, None


def openvpn_pids():
    pids = []
    if not Path("/proc").is_dir():
        return []
    for p in Path("/proc").iterdir():
        if p.name.isdigit():
            try:
                if (p / "comm").read_text().strip() == "openvpn":
                    pids.append(int(p.name))
            except OSError:
                pass
    return pids


def own_openvpn_pid():
    try:
        return int(VPN_PIDF.read_text().strip())
    except (OSError, ValueError):
        return None


class Reconnector:
    """Decides when a dropped htb-tray VPN connection should be restarted."""

    DELAYS = (5, 15, 30)

    def __init__(self):
        self.armed = False
        self.attempts = 0
        self.pending = None

    def start(self):
        self.armed, self.attempts, self.pending = True, 0, None

    def stop(self):
        self.armed, self.pending = False, None

    def tick(self, now, pid_alive, connected):
        if not self.armed:
            return "none"
        if connected:
            self.attempts, self.pending = 0, None
            return "none"
        if pid_alive:
            return "none"
        if self.pending is None:
            if self.attempts >= len(self.DELAYS):
                self.armed = False
                return "give_up"
            self.pending = now + self.DELAYS[self.attempts]
            return "none"
        if now >= self.pending:
            self.attempts += 1
            self.pending = None
            return "reconnect"
        return "none"


def find_ovpn(cfg):
    def available(path):
        try:
            return path.is_file()
        except OSError:
            return False

    seen = []
    for p in cfg["recent"]:
        if isinstance(p, str) and available(Path(p)) and p not in seen:
            seen.append(p)
    found = []
    for d in OVPN_DIRS:
        dp = Path.home() / d
        if dp.is_dir():
            found += [f for f in dp.glob("*.ovpn") if available(f)]
    dated = []
    for f in found:
        try:
            dated.append((f.stat().st_mtime, f))
        except OSError:  # vanished between glob and stat
            pass
    dated.sort(key=lambda x: x[0], reverse=True)
    for _, f in dated:
        s = str(f.resolve())
        if s not in seen:
            seen.append(s)
    return seen[:15]
