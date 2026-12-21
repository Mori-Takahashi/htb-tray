"""Check tracked files before publication without printing IPs or secret values."""

import ipaddress
import re
import subprocess
from pathlib import Path

DOC_NETS = tuple(
    map(
        ipaddress.ip_network,
        (
            "192.0.2.0/24",
            "198.51.100.0/24",
            "203.0.113.0/24",
            "2001:db8::/32",
        ),
    )
)
ADDRESS = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?!\d)|(?:[\da-fA-F]{0,4}:){2,7}[\da-fA-F]{0,4}")
PRIVATE_FILE = re.compile(
    r"(^\.env($|\.)|\.(ovpn|pem|p12|pfx|key|crt|auth|log)$|^(config\.json|auth\.txt)$)", re.I
)


def unexpected(line):
    for match in ADDRESS.finditer(line):
        try:
            ip = ipaddress.ip_address(match.group())
        except ValueError:
            continue
        if ip.is_loopback or ip.is_unspecified or any(ip in net for net in DOC_NETS):
            continue
        # The Linux import filter intentionally matches the entire private /8.
        if line[match.start() :].startswith("10.0.0.0/8"):
            continue
        return True
    return False


def main():
    failed = False
    for name in subprocess.check_output(["git", "ls-files", "-z"]).split(b"\0"):
        if not name:
            continue
        path = Path(name.decode())
        if PRIVATE_FILE.search(path.name) or path.is_symlink() or unexpected(name.decode()):
            print("Review sensitive file or symlink in tracked files")
            failed = True
            continue
        for number, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
            if unexpected(line):
                print(f"{path}:{number} unexpected IP address")
                failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
