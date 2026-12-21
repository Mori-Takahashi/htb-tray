#!/usr/bin/env bash
# Install test for the htb-tray .deb in a FRESH kalilinux/kali-rolling container (runs as root).
# The repo is mounted at /src and the .deb must already be built into /src/dist:
#   MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W):/src" kalilinux/kali-rolling bash /src/ci/kali-test.sh
set -euo pipefail

export DEBIAN_FRONTEND=noninteractive
export PYTHONDONTWRITEBYTECODE=1

step() { printf '\n=== %s\n' "$*"; }
fail() { echo "FAIL: $*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || fail "must run as root inside the test container"
VERSION="$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' /src/htb_tray/__init__.py)"
[ -n "$VERSION" ] || fail "cannot read __version__ from /src/htb_tray/__init__.py"
DEB="/src/dist/htb-tray_${VERSION}_all.deb"
[ -f "$DEB" ] || fail "missing $DEB (build it first: ci/dev.sh packaging/build-deb.sh)"

HELPER=/usr/lib/htb-tray/htb-tray-helper
LEGACY_HELPER=/usr/local/sbin/htb-tray-helper
LEGACY_SUDOERS=/etc/sudoers.d/htb-tray
PKG_SUDOERS=/etc/sudoers.d/htb-tray-pkg

in_group() { id -nG "$1" | grep -qw htb-tray; }

step "1. apt-get update + python3-pytest (+ sudo: every legacy install had it)"
apt-get update -q
apt-get install -y -q --no-install-recommends python3-pytest sudo

step "2. legacy install.sh scenario"
useradd -m alice
mkdir -p /usr/local/sbin
cat > "$LEGACY_HELPER" <<'EOF'
#!/usr/bin/env python3
"""htb-tray-helper - privilegierter Helfer fuer htb-tray (legacy test stub)."""
EOF
chmod 0755 "$LEGACY_HELPER"
printf '%s\n' \
    "alice ALL=(root) NOPASSWD: $LEGACY_HELPER" \
    "ghost ALL=(root) NOPASSWD: $LEGACY_HELPER" > "$LEGACY_SUDOERS"
chmod 0440 "$LEGACY_SUDOERS"
visudo -c

step "3. install the .deb (pulls dependencies)"
apt-get install -y -q "$DEB" 2>&1 | tee /root/install.log
grep -q "run /usr/bin/htb-tray --migrate" /root/install.log || fail "postinst migration notice missing"

step "4. migration + sudoers assertions"
in_group alice || fail "alice is not in group htb-tray"
if id ghost >/dev/null 2>&1; then fail "user ghost must not exist"; fi
[ ! -e "$LEGACY_SUDOERS" ] || fail "legacy sudoers file still present"
[ ! -e "$LEGACY_HELPER" ] || fail "legacy helper still present"
visudo -c
[ "$(stat -c %a "$PKG_SUDOERS")" = 440 ] || fail "sudoers mode is $(stat -c %a "$PKG_SUDOERS"), want 440"
[ "$(stat -c %U:%G "$PKG_SUDOERS")" = root:root ] || fail "sudoers not owned by root:root"
[ "$(stat -c %a:%U:%G "$HELPER")" = 755:root:root ] || fail "helper is $(stat -c %a:%U:%G "$HELPER")"
[ -f /usr/share/polkit-1/actions/io.github.mori-takahashi.htb-tray.policy ] || fail "polkit policy missing"
[ -f /usr/share/applications/htb-tray.desktop ] || fail "desktop file missing"

step "5. launcher + passwordless sudo via group"
[ "$(htb-tray --version)" = "htb-tray $VERSION" ] || fail "htb-tray --version: $(htb-tray --version)"
sudo -u alice sudo -n -l "$HELPER"

step "6. helper real run (hosts-write)"
echo '{"entries":[{"ip":"192.0.2.5","hosts":["box.htb"],"note":"22","enabled":true}]}' \
    | "$HELPER" hosts-write
htb-tray list | grep -q box.htb || fail "box.htb not listed"

step "7. helper passwordless off/on"
SUDO_UID="$(id -u alice)" "$HELPER" passwordless off
if in_group alice; then fail "alice still in group after passwordless off"; fi
SUDO_UID="$(id -u alice)" "$HELPER" passwordless on
in_group alice || fail "alice not in group after passwordless on"

step "8. pytest suite + GUI selftest"
(cd /src && QT_QPA_PLATFORM=offscreen python3 -m pytest -q -p no:cacheprovider)
QT_QPA_PLATFORM=offscreen htb-tray --selftest

step "8b. postinst quarantines an invalid sudoers file"
echo 'this is not valid sudoers syntax (' > "$PKG_SUDOERS"
/var/lib/dpkg/info/htb-tray.postinst configure "$VERSION" 2> /root/postinst.err || { cat /root/postinst.err >&2; fail "postinst failed"; }
cat /root/postinst.err >&2
grep -q "visudo: " /root/postinst.err || fail "quarantine warning lacks visudo's output"
[ ! -e "$PKG_SUDOERS" ] || fail "invalid sudoers file was not moved away"
[ -e /etc/sudoers.d/.htb-tray-pkg.invalid ] || fail "invalid sudoers file not kept as .invalid"
visudo -c
# the restore command postinst recommends
apt-get install -y -q --reinstall -o Dpkg::Options::=--force-confmiss "$DEB"
[ "$(stat -c %a "$PKG_SUDOERS")" = 440 ] || fail "restored sudoers file missing or wrong mode"
visudo -c
sudo -u alice sudo -n -l "$HELPER"

step "9. foreign rule in legacy sudoers is kept on reinstall"
printf '%s\n' \
    "alice ALL=(root) NOPASSWD: $LEGACY_HELPER" \
    "bob ALL=(ALL) ALL" > "$LEGACY_SUDOERS"
chmod 0440 "$LEGACY_SUDOERS"
apt-get install -y -q --reinstall "$DEB"
[ -e "$LEGACY_SUDOERS" ] || fail "legacy sudoers with a foreign rule was removed"
visudo -c

step "9b. lines that only look like the legacy rule keep the file (no migration)"
alice_groups_before="$(id -G alice)"
for rule in \
    "%sudo ALL=(root) NOPASSWD: $LEGACY_HELPER" \
    "alice,bob ALL=(root) NOPASSWD: $LEGACY_HELPER" \
    "ALICE ALL=(root) NOPASSWD: $LEGACY_HELPER" \
    "#1000 ALL=(root) NOPASSWD: $LEGACY_HELPER" \
    "#includedir /etc/htb-tray-test.d"; do
    printf '%s\n' "$rule" "alice ALL=(root) NOPASSWD: $LEGACY_HELPER" > "$LEGACY_SUDOERS"
    chmod 0440 "$LEGACY_SUDOERS"
    apt-get install -y -q --reinstall "$DEB" >/dev/null
    [ -e "$LEGACY_SUDOERS" ] || fail "legacy sudoers removed although it contains: $rule"
done
[ "$(id -G alice)" = "$alice_groups_before" ] || fail "group membership of alice changed"

step "9c. exact legacy line with CRLF / trailing blanks still migrates"
useradd -m carol
printf 'carol ALL=(root) NOPASSWD: %s  \r\n# comment\r\n' "$LEGACY_HELPER" > "$LEGACY_SUDOERS"
chmod 0440 "$LEGACY_SUDOERS"
apt-get install -y -q --reinstall "$DEB" > /root/postinst.err 2>&1 || { cat /root/postinst.err >&2; fail "reinstall failed"; }
cat /root/postinst.err >&2
[ ! -e "$LEGACY_SUDOERS" ] || fail "exact legacy file with CRLF was not removed"
in_group carol || fail "carol not migrated into group htb-tray"
grep -q "users now in group htb-tray: carol[[:space:]]*$" /root/postinst.err || fail "migration message does not list carol"
visudo -c

step "9d. warning for a pre-existing non-system htb-tray group"
gid="$(getent group htb-tray | cut -d: -f3)"
groupmod -g 5000 htb-tray
/var/lib/dpkg/info/htb-tray.postinst configure "$VERSION" 2> /root/postinst.err || { cat /root/postinst.err >&2; fail "postinst failed"; }
grep -q "non-system group (gid 5000)" /root/postinst.err || fail "no warning for non-system group"
groupmod -g "$gid" htb-tray

step "10. purge"
apt-get purge -y -q htb-tray
if getent group htb-tray >/dev/null; then fail "group htb-tray still exists after purge"; fi
grep -q 'htb-tray managed' /etc/hosts || fail "managed /etc/hosts block was removed"
[ ! -e /usr/lib/htb-tray ] || fail "/usr/lib/htb-tray left behind: $(find /usr/lib/htb-tray | head)"
[ ! -e /etc/sudoers.d/htb-tray-pkg ] || fail "packaged sudoers file left behind after purge"
[ ! -e /etc/sudoers.d/.htb-tray-pkg.invalid ] || fail "quarantined sudoers file left behind after purge"
visudo -c

echo
echo "ALL OK"
