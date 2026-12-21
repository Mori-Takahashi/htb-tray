import subprocess
from types import SimpleNamespace

import pytest

from htb_tray import privileged


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    privileged.reset_cache()
    monkeypatch.setattr(privileged, "helper_path", lambda: "/h")
    yield
    privileged.reset_cache()


def cp(rc=0, out="", err=""):
    return subprocess.CompletedProcess([], rc, out, err)


def test_not_in_group_is_not_passwordless(monkeypatch):
    calls = []
    monkeypatch.setattr(privileged, "in_group", lambda: False)
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: calls.append(a) or cp())
    assert privileged.passwordless_active() is False
    assert not calls  # sudo is not even asked


def test_in_group_and_sudo_listing_ok(monkeypatch):
    monkeypatch.setattr(privileged, "in_group", lambda: True)
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: cp(0))
    assert privileged.passwordless_active() is True


def test_in_group_checks_session_groups(monkeypatch):
    monkeypatch.setattr(privileged.grp, "getgrnam", lambda n: SimpleNamespace(gr_gid=777))
    monkeypatch.setattr(privileged.os, "getgroups", lambda: [1, 777])
    assert privileged.in_group()
    monkeypatch.setattr(privileged.os, "getgroups", lambda: [1])
    assert not privileged.in_group()

    def missing(n):
        raise KeyError(n)
    monkeypatch.setattr(privileged.grp, "getgrnam", missing)
    assert not privileged.in_group()


def test_run_helper_falls_back_to_pkexec_when_sudo_wants_password(monkeypatch):
    monkeypatch.setattr(privileged, "in_group", lambda: True)
    cmds = []

    def run(cmd, **kw):
        cmds.append(cmd[:2])
        if cmd[:2] == ["sudo", "-n"] and "-l" not in cmd:
            return cp(1, err="sudo: a password is required")
        return cp(0, out="done")
    monkeypatch.setattr(subprocess, "run", run)
    assert privileged.run_helper(["hosts-write"]) == (True, "done")
    assert cmds[-1][0] == "pkexec"
    assert privileged.passwordless_active() is False  # remembered


def test_run_helper_fallback_on_terminal_required(monkeypatch):
    monkeypatch.setattr(privileged, "in_group", lambda: True)

    def run(cmd, **kw):
        if cmd[0] == "sudo" and "-l" not in cmd:
            return cp(1, err="sudo: A terminal is required to read the password")
        return cp(0, out="ok")
    monkeypatch.setattr(subprocess, "run", run)
    assert privileged.run_helper(["vpn-stop"]) == (True, "ok")


def test_run_helper_real_error_is_not_retried(monkeypatch):
    monkeypatch.setattr(privileged, "in_group", lambda: True)
    n = []

    def run(cmd, **kw):
        n.append(cmd[0])
        return cp(0) if "-l" in cmd else cp(1, err="Invalid IP")
    monkeypatch.setattr(subprocess, "run", run)
    assert privileged.run_helper(["hosts-write"]) == (False, "Invalid IP")
    assert n.count("pkexec") == 0


def test_sudo_call_forces_c_locale(monkeypatch):
    monkeypatch.setattr(privileged, "in_group", lambda: True)
    envs = []

    def run(cmd, **kw):
        if "-l" not in cmd:
            envs.append(kw.get("env"))
        return cp(0)
    monkeypatch.setattr(subprocess, "run", run)
    privileged.run_helper(["vpn-stop"])
    assert envs[0]["LC_ALL"] == "C"


def test_helper_error_mentioning_password_is_not_retried(monkeypatch):
    monkeypatch.setattr(privileged, "in_group", lambda: True)
    cmds = []

    def run(cmd, **kw):
        cmds.append(cmd[0])
        return cp(0) if "-l" in cmd else cp(1, err="openvpn: a password is required")
    monkeypatch.setattr(subprocess, "run", run)
    assert privileged.run_helper(["vpn-start"]) == (False, "openvpn: a password is required")
    assert "pkexec" not in cmds
