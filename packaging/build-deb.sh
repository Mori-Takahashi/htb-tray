#!/bin/sh
# Builds dist/htb-tray_<version>_all.deb from the source tree.
# Needs dpkg-deb, visudo (sudo) and python3; run it in the dev container:  ci/dev.sh packaging/build-deb.sh
set -eu
cd "$(dirname "$0")/.."
umask 022

die() { echo "build-deb: $*" >&2; exit 1; }

for tool in dpkg-deb visudo python3 md5sum gzip; do
    command -v "$tool" >/dev/null || die "$tool not found"
done

VERSION=$(sed -n 's/^__version__ = "\([^"]*\)"$/\1/p' htb_tray/__init__.py)
case "$VERSION" in
    '' | *[!0-9A-Za-z.+~-]*) die "cannot read a valid __version__ from htb_tray/__init__.py: '$VERSION'" ;;
esac

POLICY=io.github.mori-takahashi.htb-tray.policy
SUDOERS_RULE='%htb-tray ALL=(root) NOPASSWD: /usr/lib/htb-tray/htb-tray-helper'

# Stage outside the (possibly Windows-mounted) repo so file modes are real.
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT
ROOT="$STAGE/htb-tray"
mkdir "$ROOT"

# --- payload
find htb_tray -name __pycache__ -prune -o -type f -name '*.py' -print | LC_ALL=C sort |
    while IFS= read -r f; do
        install -D -m 0644 "$f" "$ROOT/usr/lib/htb-tray/$f"
    done
install -D -m 0755 helper/htb-tray-helper "$ROOT/usr/lib/htb-tray/htb-tray-helper"
install -D -m 0755 packaging/htb-tray "$ROOT/usr/bin/htb-tray"
install -D -m 0440 packaging/sudoers-htb-tray-pkg "$ROOT/etc/sudoers.d/htb-tray-pkg"
install -D -m 0644 packaging/htb-tray.desktop "$ROOT/usr/share/applications/htb-tray.desktop"
install -D -m 0644 packaging/htb-tray.svg "$ROOT/usr/share/icons/hicolor/scalable/apps/htb-tray.svg"
install -D -m 0644 "packaging/$POLICY" "$ROOT/usr/share/polkit-1/actions/$POLICY"
install -D -m 0644 packaging/copyright "$ROOT/usr/share/doc/htb-tray/copyright"
mkdir -p "$ROOT/usr/share/man/man1"
gzip -9nc packaging/htb-tray.1 > "$ROOT/usr/share/man/man1/htb-tray.1.gz"
{
    printf 'htb-tray (%s) unstable; urgency=medium\n\n' "$VERSION"
    printf '  * Release %s, see https://github.com/Mori-Takahashi/htb-tray/releases\n\n' "$VERSION"
    printf ' -- Mori-Takahashi <171941191+Mori-Takahashi@users.noreply.github.com>  %s\n' \
        "$(git log -1 --format=%aD 2>/dev/null || date -R)"
} | gzip -9n > "$ROOT/usr/share/doc/htb-tray/changelog.gz"
chmod 0644 "$ROOT/usr/share/doc/htb-tray/changelog.gz"

# --- validation: a broken sudoers.d file would break sudo system-wide
visudo -cf "$ROOT/etc/sudoers.d/htb-tray-pkg" >/dev/null || die "sudoers file does not pass visudo -c"
grep -qxF "$SUDOERS_RULE" "$ROOT/etc/sudoers.d/htb-tray-pkg" || die "sudoers rule is not exactly: $SUDOERS_RULE"
python3 -c 'import sys, xml.dom.minidom; [xml.dom.minidom.parse(p) for p in sys.argv[1:]]' \
    "$ROOT/usr/share/polkit-1/actions/$POLICY" "$ROOT/usr/share/icons/hicolor/scalable/apps/htb-tray.svg" ||
    die "invalid XML in polkit policy or icon"
for s in postinst prerm postrm; do sh -n "packaging/debian/$s" || die "syntax error in $s"; done

# --- control area
INSTALLED_SIZE=$(du -sk "$ROOT" | cut -f1)
mkdir -m 0755 "$ROOT/DEBIAN"
sed -e "s/@VERSION@/$VERSION/" -e "s/@INSTALLED_SIZE@/$INSTALLED_SIZE/" packaging/debian/control.in \
    > "$ROOT/DEBIAN/control"
install -m 0644 packaging/debian/conffiles "$ROOT/DEBIAN/conffiles"
install -m 0755 packaging/debian/postinst "$ROOT/DEBIAN/postinst"
install -m 0755 packaging/debian/prerm "$ROOT/DEBIAN/prerm"
install -m 0755 packaging/debian/postrm "$ROOT/DEBIAN/postrm"
(cd "$ROOT" && find . -path ./DEBIAN -prune -o -path ./etc -prune -o -type f -print | sed 's|^\./||' |
    LC_ALL=C sort | while IFS= read -r f; do md5sum "$f"; done) > "$ROOT/DEBIAN/md5sums"
chmod 0644 "$ROOT/DEBIAN/control" "$ROOT/DEBIAN/md5sums"

mkdir -p dist
DEB="dist/htb-tray_${VERSION}_all.deb"
dpkg-deb --root-owner-group -Zxz --build "$ROOT" "$DEB" >/dev/null
echo "built $DEB"
