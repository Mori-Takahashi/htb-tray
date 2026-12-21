"""Qt-free update logic: release selection, checksum verification, install command."""
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

REPO = "Mori-Takahashi/htb-tray"
API_URL = f"https://api.github.com/repos/{REPO}/releases"
CHECK_INTERVAL = 6 * 3600
SUMS_NAME = "SHA256SUMS"
_VERSION_RE = re.compile(r"^v?([0-9]{1,9})\.([0-9]{1,9})\.([0-9]{1,9})$")


@dataclass
class Release:
    version: str
    tag: str
    notes: str
    deb_url: str
    sums_url: str
    html_url: str
    prerelease: bool


def parse_version(tag: str) -> tuple[int, int, int] | None:
    m = _VERSION_RE.fullmatch(tag) if isinstance(tag, str) else None
    return tuple(int(x) for x in m.groups()) if m else None


def parse_releases(body: bytes, *, preview: bool) -> list[dict]:
    """GitHub returns a single latest stable release or a list in preview mode."""
    data = json.loads(body)
    if preview and isinstance(data, list):
        return [r for r in data if isinstance(r, dict)]
    if not preview and isinstance(data, dict) and parse_version(data.get("tag_name")):
        return [data]
    raise ValueError("unexpected GitHub response")


def deb_asset_name(version: str) -> str:
    return f"htb-tray_{version}_all.deb"


def _asset_url(assets, tag: str, name: str) -> str | None:
    if not isinstance(assets, list):
        return None
    expected = f"https://github.com/{REPO}/releases/download/{tag}/{name}"
    matches = [a for a in assets if isinstance(a, dict) and a.get("name") == name]
    if len(matches) == 1 and matches[0].get("browser_download_url") == expected:
        return expected
    return None


def pick_release(releases: list[dict], current: str, *, allow_prerelease: bool,
                 skip: str) -> Release | None:
    cur = parse_version(current)
    if cur is None:
        return None
    best, best_v = None, cur
    for r in releases if isinstance(releases, list) else []:
        try:
            if not isinstance(r, dict) or r.get("draft"):
                continue
            pre = bool(r.get("prerelease"))
            if pre and not allow_prerelease:
                continue
            tag = r.get("tag_name")
            v = parse_version(tag)
            if v is None or (best_v is not None and v <= best_v):
                continue
            version = tag.lstrip("v")
            if version == skip:
                continue
            deb = _asset_url(r.get("assets"), tag, deb_asset_name(version))
            sums = _asset_url(r.get("assets"), tag, SUMS_NAME)
            if not deb or not sums:
                continue
            notes = r.get("body")
            best, best_v = Release(version, tag, notes if isinstance(notes, str) else "", deb, sums,
                                   f"https://github.com/{REPO}/releases/tag/{tag}",
                                   pre), v
        except Exception:  # malformed entry: unusable, never fatal
            continue
    return best


def should_auto_check(cfg, now: float) -> bool:
    elapsed = now - cfg["update_last_check"]
    return bool(cfg["update_check"]) and not 0 <= elapsed < CHECK_INTERVAL


def verify_sha256(path: Path, sums_text: str, filename: str) -> bool:
    expected = None
    for line in sums_text.splitlines():
        parts = line.split(None, 1)
        if len(parts) == 2 and parts[1].strip().lstrip("*") == filename:
            if expected is not None:
                return False
            expected = parts[0].lower()
    if not expected:
        return False
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
    except OSError:
        return False
    return h.hexdigest() == expected


def allow_prerelease_env(env) -> bool:
    return env.get("HTB_TRAY_UPDATE_PRERELEASE") == "1"


def install_command(deb: Path) -> list[str]:
    return ["pkexec", "apt-get", "install", "-y",
            "-o", "Dpkg::Options::=--force-confdef", "-o", "Dpkg::Options::=--force-confold",
            str(deb.resolve())]
