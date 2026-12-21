"""Desktop integration: autostart entry and the XFCE Super+H shortcut."""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import htb_tray
from htb_tray.i18n import tr

SHORTCUT_KEY = "<Super>h"
PACKAGED_DIR = Path("/usr/lib/htb-tray")
_XFCONF = ["xfconf-query", "-c", "xfce4-keyboard-shortcuts", "-p", f"/commands/custom/{SHORTCUT_KEY}"]


def autostart_file() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "autostart" / "htb-tray.desktop"


def is_packaged() -> bool:
    return PACKAGED_DIR in Path(htb_tray.__file__).resolve().parents


def launch_command() -> str:
    if is_packaged():
        return "/usr/bin/htb-tray"
    repo = Path(htb_tray.__file__).resolve().parent.parent
    return f"env PYTHONPATH={repo} {sys.executable} -m htb_tray"


def desktop_entry(exec_cmd: str, autostart: bool) -> str:
    lines = ["[Desktop Entry]", "Type=Application", "Name=HTB Tray",
             "Comment=HackTheBox VPN and hosts tray", f"Exec={exec_cmd}",
             "Icon=htb-tray", "Terminal=false", "Categories=Network;Security;"]
    if autostart:
        lines.append("X-GNOME-Autostart-enabled=true")
    return "\n".join(lines) + "\n"


def autostart_enabled() -> bool:
    return autostart_file().is_file()


def set_autostart(enabled: bool) -> None:
    f = autostart_file()
    if enabled:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(desktop_entry(launch_command(), True))
    else:
        f.unlink(missing_ok=True)


def _query(run) -> str | None:
    p = run(_XFCONF, capture_output=True, text=True)
    if p.returncode != 0 or not p.stdout.strip():
        return None
    return p.stdout.strip()


def _is_ours(value: str) -> bool:
    return "htb-tray" in value or "htb_tray" in value


def shortcut_status(run=subprocess.run) -> str:
    """'unsupported' (no xfconf), 'free', 'ours' or 'taken'."""
    if not shutil.which("xfconf-query"):
        return "unsupported"
    value = _query(run)
    if value is None:
        return "free"
    return "ours" if _is_ours(value) else "taken"


def set_shortcut(enabled: bool, run=subprocess.run) -> bool:
    """Create/remove our Super+H shortcut; never touches a foreign one."""
    status = shortcut_status(run)
    if status in ("unsupported", "taken"):
        return False
    if enabled:
        if status == "ours":
            return True
        p = run(_XFCONF + ["-n", "-t", "string", "-s", f"{launch_command()} add"],
                capture_output=True, text=True)
        return p.returncode == 0
    if status == "free":
        return True
    return run(_XFCONF + ["-r"], capture_output=True, text=True).returncode == 0


LEGACY_EXEC = re.compile(r"\.local/bin/htb-tray(\s|$)")
LEGACY_SCRIPT_MARK = "htb-tray - Tray-Tool"


def _exec_is_legacy(text: str) -> bool:
    for line in text.splitlines():
        if line.startswith("Exec=") and LEGACY_EXEC.search(line[5:]):
            return True
    return False


def _is_legacy_script(f: Path) -> bool:
    # For a symlink the target is checked (open follows it); only the link is ever removed.
    if not f.is_file():  # also False for dangling symlinks
        return False
    try:
        with f.open(errors="replace") as fh:
            head = [fh.readline() for _ in range(5)]
    except OSError:
        return False
    return any(LEGACY_SCRIPT_MARK in line for line in head)


def migrate_legacy(home: Path, run=subprocess.run) -> tuple[list[str], bool]:
    """Clean up an old install.sh installation. Idempotent, never raises.

    Returns (translated actions, ok); ok is False if any step failed.
    """
    done, ok = [], True
    script = home / ".local/bin/htb-tray"
    try:
        if (script.exists() or script.is_symlink()) and _is_legacy_script(script):
            script.unlink()
            done.append(tr("migrate.removed", path=str(script)))
    except OSError:
        ok = False
    entry = home / ".local/share/applications/htb-tray.desktop"
    try:
        if entry.is_file() and _exec_is_legacy(entry.read_text(errors="replace")):
            entry.unlink()
            done.append(tr("migrate.removed", path=str(entry)))
    except OSError:
        ok = False
    base = os.environ.get("XDG_CONFIG_HOME") or str(home / ".config")
    auto = Path(base) / "autostart" / "htb-tray.desktop"
    try:
        if auto.is_file() and _exec_is_legacy(auto.read_text(errors="replace")):
            auto.write_text(desktop_entry(launch_command(), True))
            done.append(tr("migrate.autostart"))
    except OSError:
        ok = False
    try:
        if shutil.which("xfconf-query"):
            value = _query(run)
            if value and LEGACY_EXEC.search(value):
                p = run(_XFCONF + ["-n", "-t", "string", "-s", f"{launch_command()} add"],
                        capture_output=True, text=True)
                if p.returncode == 0:
                    done.append(tr("migrate.shortcut"))
                else:
                    ok = False
    except (OSError, subprocess.SubprocessError):
        ok = False
    return done, ok
