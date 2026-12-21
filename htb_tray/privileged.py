"""Access to the root helper (sudoers rule if present, otherwise pkexec)."""
import grp
import os
import pwd
import subprocess

from .i18n import tr

HELPER = "/usr/lib/htb-tray/htb-tray-helper"
LEGACY_HELPER = "/usr/local/sbin/htb-tray-helper"
GROUP = "htb-tray"

_use_sudo: bool | None = None


def helper_path() -> str | None:
    for p in (HELPER, LEGACY_HELPER):
        if os.path.exists(p):
            return p
    return None


def reset_cache() -> None:
    global _use_sudo
    _use_sudo = None


def in_group() -> bool:
    """True if this session's group list (fixed at login, which sudo uses) contains htb-tray."""
    try:
        return grp.getgrnam(GROUP).gr_gid in os.getgroups()
    except KeyError:
        return False


def passwordless_configured() -> bool:
    """True if the user is a member of the group in /etc/group (may not apply to this session yet)."""
    try:
        return pwd.getpwuid(os.getuid()).pw_name in grp.getgrnam(GROUP).gr_mem
    except KeyError:
        return False


def passwordless_pending() -> bool:
    """True if a change of the passwordless mode waits for the next login."""
    return passwordless_configured() != passwordless_active()


def passwordless_active() -> bool:
    """True if this session can run the helper via sudo without a password."""
    global _use_sudo
    if _use_sudo is None:
        path = helper_path() or HELPER
        if not in_group():
            _use_sudo = False
        else:
            try:
                _use_sudo = subprocess.run(["sudo", "-n", "-l", path], capture_output=True).returncode == 0
            except OSError:
                _use_sudo = False
    return _use_sudo


def _needs_password(p) -> bool:
    err = (p.stderr or "").lstrip().lower()
    return (p.returncode == 1 and err.startswith("sudo:")
            and ("password is required" in err or "terminal is required" in err))


def run_helper(args: list[str], data: str | None = None) -> tuple[bool, str]:
    """Run the root helper: passwordless via sudoers rule, otherwise pkexec dialog."""
    global _use_sudo
    helper = helper_path()
    if helper is None:
        return False, tr("priv.missing", helper=HELPER)
    use_sudo = passwordless_active()
    for _ in range(2):
        cmd = (["sudo", "-n", helper] if use_sudo else ["pkexec", helper]) + args
        try:
            env = {**os.environ, "LC_ALL": "C"} if use_sudo else None  # sudo's message must be English
            p = subprocess.run(cmd, input=data, capture_output=True, text=True,
                               timeout=60 if use_sudo else 180, env=env)
        except subprocess.TimeoutExpired:
            return False, tr("priv.timeout")
        if use_sudo and _needs_password(p):  # detection was wrong: fall back to pkexec once
            _use_sudo = use_sudo = False
            continue
        break
    if p.returncode != 0:
        if p.returncode in (126, 127) and not use_sudo:
            return False, tr("priv.auth_cancelled")
        return False, (p.stderr or p.stdout).strip() or tr("priv.exit_code", code=p.returncode)
    return True, p.stdout.strip()
