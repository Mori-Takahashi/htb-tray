"""htb-tray - tray tool for HackTheBox: OpenVPN + /etc/hosts GUI.

Usage:
  htb-tray                        start the tray
  htb-tray add                    open the quick-add dialog in the running tray
  htb-tray add IP HOST... [-p P]  add directly, e.g.  htb-tray add 192.0.2.5 box dev -p 22,80
  htb-tray hosts                  open the hosts window
  htb-tray list                   print managed entries
  htb-tray ip                     print the tun IP
  htb-tray --migrate              clean up an old install.sh installation
  htb-tray --version              print the version
  htb-tray --selftest             start the GUI briefly and exit (CI)
"""
import os
import sys

from . import __version__
from .core import Config, HostsStore, merge_note, read_hosts, vpn_status
from .i18n import resolve_language, set_language, tr


def cli(args: list[str]) -> int:
    cfg = Config()
    cmd = args[0]
    if cmd == "ip":
        _iface, ip = vpn_status()
        if not ip:
            print(tr("cli.no_vpn"), file=sys.stderr)
            return 1
        print(ip)
        return 0
    if cmd == "list":
        for e in read_hosts()[0]:
            flag = " " if e["enabled"] else "#"
            print(f"{flag} {e['ip']:<16} {' '.join(e['hosts'])}" + (f"   [{e['note']}]" if e["note"] else ""))
        return 0
    # add
    pos, ports, it = [], "", iter(args[1:])
    for a in it:
        if a in ("-p", "--ports", "-n", "--note"):
            ports = merge_note(ports, next(it, ""))
        else:
            pos.append(a)
    store = HostsStore(cfg)
    ok, msg, ip = store.add("", " ".join(pos), ports)
    print(msg, file=sys.stdout if ok else sys.stderr)
    if ok:
        cfg["last_ip"] = ip
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    set_language(resolve_language(Config()["language"], os.environ))
    if args and args[0] in ("-h", "--help", "help"):
        print(tr("cli.usage"))
        return 0
    if args and args[0] in ("-V", "--version"):
        print(f"htb-tray {__version__}")
        return 0
    if args and (args[0] in ("ip", "list") or (args[0] == "add" and len(args) > 1)):
        return cli(args)
    if args and args[0] == "--migrate":
        from pathlib import Path

        from .desktop import migrate_legacy
        done, ok = migrate_legacy(Path.home())
        for line in done or ([tr("migrate.nothing")] if ok else []):
            print(line)
        return 0 if ok else 1
    if args and args[0] == "--selftest":
        from .gui.app import run_gui
        return run_gui(None, selftest=True)
    if not args or args[0] in ("add", "hosts", "tray"):
        from .gui.app import run_gui
        return run_gui(None if not args or args[0] == "tray" else args[0])
    print(tr("cli.usage"))
    return 2


if __name__ == "__main__":
    sys.exit(main())
