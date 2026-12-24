#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' compactgui/__init__.py)
STAGE=build/deb
rm -rf "$STAGE" && mkdir -p "$STAGE/DEBIAN" dist
umask 022
make install DESTDIR="$PWD/$STAGE" PREFIX=/usr
install -Dm644 /dev/stdin "$STAGE/usr/share/doc/compactgui-linux/copyright" <<EOF
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Source: https://github.com/oguzhan-ozi/CompactGUI-Linux

Files: *
Copyright: 2026 Oğuzhan Arslan
License: GPL-3
 On Debian systems the full text is in /usr/share/common-licenses/GPL-3.
EOF
cat > "$STAGE/DEBIAN/control" <<EOF
Package: compactgui-linux
Version: $VERSION
Architecture: all
Section: utils
Priority: optional
Maintainer: Oğuzhan Arslan <oguzhan-ozi@users.noreply.github.com>
Homepage: https://github.com/oguzhan-ozi/CompactGUI-Linux
Installed-Size: $(du -sk "$STAGE/usr" | cut -f1)
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-4.0 (>= 4.12), gir1.2-adw-1 (>= 1.5), libzstd1
Description: Make games and folders smaller with Btrfs compression
 Compresses games, programs and folders transparently on Btrfs drives, without
 administrator rights. Shows the savings of every mode in advance, lists Steam
 games and keeps watched folders compressed after updates.
EOF
dpkg-deb --root-owner-group -Zxz --build "$STAGE" "dist/compactgui-linux_${VERSION}_all.deb"
