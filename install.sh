#!/usr/bin/env bash
# htb-tray installer: downloads the latest release .deb, verifies its checksum and installs it.
#   curl -fsSL https://raw.githubusercontent.com/Mori-Takahashi/htb-tray/main/install.sh | bash
#   ./install.sh --uninstall
set -euo pipefail

API="https://api.github.com/repos/Mori-Takahashi/htb-tray/releases/latest"

die() { echo "htb-tray installer: $*" >&2; exit 1; }

[ "$(id -u)" -ne 0 ] || die "run as your normal user, not root (sudo is used where needed)"

if [ "${1:-}" = "--uninstall" ]; then
    sudo apt-get remove -y htb-tray </dev/null
    # apt cannot reach into home directories: drop our autostart entry if it points at the package
    auto="${XDG_CONFIG_HOME:-$HOME/.config}/autostart/htb-tray.desktop"
    if [ -f "$auto" ] && grep -qx 'Exec=/usr/bin/htb-tray' "$auto"; then
        rm -f "$auto"
        echo "removed autostart entry $auto"
    fi
    exit 0
fi

command -v curl >/dev/null || die "curl is required (sudo apt install curl)"
command -v python3 >/dev/null || die "python3 is required"

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

fetch() { curl -fsSL --proto '=https' --tlsv1.2 --connect-timeout 15 --max-time 120 "$@"; }

fetch "$API" -o "$tmp/release.json" || die "could not query the latest release (GitHub API unreachable or rate-limited)"

tag="$(python3 - "$tmp/release.json" <<'PYTHON'
import json, re, sys
with open(sys.argv[1]) as f:
    release = json.load(f)
tag = release.get("tag_name", "")
if not re.fullmatch(r"v[0-9]+[.][0-9]+[.][0-9]+", tag) or release.get("draft") or release.get("prerelease"):
    sys.exit("Invalid stable release")
names = [a["name"] for a in release["assets"]]
for name in (f"htb-tray_{tag[1:]}_all.deb", "SHA256SUMS"):
    if names.count(name) != 1:
        sys.exit("Missing or duplicate asset: " + name)
print(tag)
PYTHON
)" || die "could not validate release"
deb="htb-tray_${tag#v}_all.deb"
base="https://github.com/Mori-Takahashi/htb-tray/releases/download/$tag"
deb_url="$base/$deb"
sums_url="$base/SHA256SUMS"

echo "Downloading $deb ..."
fetch "$deb_url" -o "$tmp/$deb"
fetch "$sums_url" -o "$tmp/SHA256SUMS"

# Verify only the line for our .deb; fail if it is missing (sha256sum -c would succeed on zero lines).
awk -v f="$deb" '{ n = $2; sub(/^\*/, "", n); if (n == f) print }' "$tmp/SHA256SUMS" > "$tmp/deb.sum"
[ "$(wc -l < "$tmp/deb.sum")" -eq 1 ] || die "expected one checksum for $deb"
(cd "$tmp" && sha256sum -c --ignore-missing deb.sum) || die "checksum mismatch - nothing installed"

sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y "$tmp/$deb" </dev/null

# Stop a legacy instance: "<...>python3 $HOME/.local/bin/htb-tray" (anchored, cannot match this script).
legacy="${HOME//./\\.}/\\.local/bin/htb-tray"
pkill -f "^[^ ]*python3?[^ ]* $legacy( |\$)" || true
/usr/bin/htb-tray --migrate || echo "Warning: legacy migration failed; run '/usr/bin/htb-tray --migrate' later." >&2

if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    setsid /usr/bin/htb-tray >/dev/null 2>&1 &
fi
echo "htb-tray installed."
