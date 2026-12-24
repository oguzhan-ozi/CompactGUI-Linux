#!/usr/bin/env bash
# Builds a self-contained AppImage: Python, GTK, libadwaita and even glibc come along, so it does not
# depend on what the distribution ships. Run it on Ubuntu 24.04 (see .github/workflows/release.yml).
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' compactgui/__init__.py)
ID=io.github.oguzhan_ozi.CompactGUILinux
ARCH=x86_64
LIBS=/usr/lib/$ARCH-linux-gnu
APPDIR=$PWD/build/AppDir
PY=$(python3 -c 'import sys; print("python%d.%d" % sys.version_info[:2])')
rm -rf "$APPDIR" && mkdir -p "$APPDIR"/{lib,typelib,gio-modules,share/glib-2.0/schemas,share/icons,share/locale} dist
make install DESTDIR="$APPDIR" PREFIX=/usr

# Python
cp "$(readlink -f /usr/bin/python3)" "$APPDIR/python3"
mkdir -p "$APPDIR/usr/lib"
cp -r "/usr/lib/$PY" "$APPDIR/usr/lib/"
rm -rf "$APPDIR/usr/lib/$PY"/{test,idlelib,tkinter,lib2to3,ensurepip,turtledemo,pydoc_data,unittest,dist-packages,__pycache__,config-*,sitecustomize.py}
cp -r /usr/lib/python3/dist-packages/gi "$APPDIR/usr/lib/$PY/gi"

# Typelibs with the libraries they load
for t in Adw-1 Gtk-4.0 Gdk-4.0 GdkWayland-4.0 GdkX11-4.0 Gsk-4.0 Graphene-1.0 GdkPixbuf-2.0 Pango-1.0 PangoCairo-1.0 PangoFT2-1.0 \
         HarfBuzz-0.0 cairo-1.0 freetype2-2.0 fontconfig-2.0 GLib-2.0 GLibUnix-2.0 GObject-2.0 Gio-2.0 GioUnix-2.0 GModule-2.0 xlib-2.0; do
  f=$(find "$LIBS/girepository-1.0" /usr/lib/girepository-1.0 -name "$t.typelib" 2>/dev/null | head -1)
  [ -z "$f" ] || cp "$f" "$APPDIR/typelib/"
done
LOADER=$(find "$LIBS"/gdk-pixbuf-2.0 -name 'libpixbufloader*svg.so' | head -1)
cp "$LOADER" "$APPDIR/lib/"
{
  for f in "$APPDIR/python3" "$LOADER" "$LIBS"/lib{adwaita-1,gtk-4,zstd}.so.? $(find "$APPDIR/usr/lib/$PY" -name '*.so'); do ldd "$f"; done
} | awk '$3 ~ /^\// {print $3}' | sort -u | xargs -I{} cp -Ln {} "$APPDIR/lib/"
cp -Ln "$LIBS"/lib{adwaita-1,gtk-4,zstd}.so.? "$APPDIR/lib/" || true
cp -L /lib64/ld-linux-x86-64.so.2 "$APPDIR/lib/"
find "$APPDIR/lib" -name '*.so*' ! -name 'ld-linux*' -exec strip --strip-unneeded {} + 2>/dev/null || true
# The loader path is filled in at start, the mount point is only known then.
GDK_PIXBUF_MODULEDIR=$(dirname "$LOADER") "$LIBS/gdk-pixbuf-2.0/gdk-pixbuf-query-loaders" "$LOADER" \
  | sed "s|$(dirname "$LOADER")|@LIB@|" > "$APPDIR/loaders.cache"

# Data
cp /usr/share/glib-2.0/schemas/org.gtk.gtk4.*.xml "$APPDIR/share/glib-2.0/schemas/"
glib-compile-schemas "$APPDIR/share/glib-2.0/schemas"
mkdir -p "$APPDIR/share/icons/Adwaita" "$APPDIR/share/icons/hicolor"
cp -r /usr/share/icons/Adwaita/{symbolic,index.theme} "$APPDIR/share/icons/Adwaita/"
cp /usr/share/icons/hicolor/index.theme "$APPDIR/share/icons/hicolor/"
cp -r "$APPDIR/usr/share/icons/hicolor/scalable" "$APPDIR/share/icons/hicolor/"
cp -r /usr/share/X11/xkb "$APPDIR/share/xkb"
install -Dm644 /usr/share/mime/mime.cache "$APPDIR/share/mime/mime.cache"  # icons are recognised through it
cp /etc/ssl/certs/ca-certificates.crt "$APPDIR/share/"
for l in tr fr es pt pt_BR de zh_CN ja hi; do
  for d in gtk40 libadwaita; do
    f=/usr/share/locale/$l/LC_MESSAGES/$d.mo
    [ -f "$f" ] || f=/usr/share/locale-langpack/$l/LC_MESSAGES/$d.mo
    [ ! -f "$f" ] || install -Dm644 "$f" "$APPDIR/share/locale/$l/LC_MESSAGES/$d.mo"
  done
done
[ -f "$APPDIR/share/locale/tr/LC_MESSAGES/gtk40.mo" ] || { echo "GTK translations missing (language-pack-gnome-*-base)" >&2; exit 1; }

cp "data/$ID.desktop" "$APPDIR/$ID.desktop"
cp "data/icons/hicolor/scalable/apps/$ID.svg" "$APPDIR/"
ln -s "$ID.svg" "$APPDIR/.DirIcon"
cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
HERE=$(dirname "$(readlink -f "$0")")
TMP=$(mktemp -d) || exit 1
trap 'rm -rf "$TMP"' EXIT
trap 'exit 143' INT TERM HUP
CACHE=$TMP/loaders.cache
sed "s|@LIB@|$HERE/lib|" "$HERE/loaders.cache" > "$CACHE"
# Stand-in for ~/.config without gtk-4.0: themes there are written for the system's GTK, not this one.
export CGUI_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
export XDG_CONFIG_HOME="$TMP/config"
mkdir "$XDG_CONFIG_HOME"
for f in "$CGUI_CONFIG_HOME"/*mimeapps.list "$CGUI_CONFIG_HOME/user-dirs.dirs"; do
  [ ! -e "$f" ] || ln -s "$f" "$XDG_CONFIG_HOME/"
done
# The bundled GTK draws with the CPU, so no graphics driver has to match the bundled libraries.
export GSK_RENDERER=cairo GDK_DISABLE=gl,vulkan GDK_DEBUG=gl-disable,vulkan-disable
export PYTHONHOME="$HERE/usr" PYTHONUTF8=1 PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
export GI_TYPELIB_PATH="$HERE/typelib" GIO_MODULE_DIR="$HERE/gio-modules" GDK_PIXBUF_MODULE_FILE="$CACHE"
export XDG_DATA_DIRS="$HERE/share:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"
export GSETTINGS_SCHEMA_DIR="$HERE/share/glib-2.0/schemas" CGUI_GTK_LOCALE="$HERE/share/locale"
[ -d /usr/share/X11/xkb ] || export XKB_CONFIG_ROOT="$HERE/share/xkb"
if [ -z "$SSL_CERT_FILE" ]; then
  for f in /etc/ssl/certs/ca-certificates.crt /etc/pki/tls/certs/ca-bundle.crt /etc/ssl/ca-bundle.pem "$HERE/share/ca-certificates.crt"; do
    [ -r "$f" ] && export SSL_CERT_FILE="$f" && break
  done
fi
unset PYTHONPATH LD_PRELOAD LD_LIBRARY_PATH
"$HERE/lib/ld-linux-x86-64.so.2" --inhibit-cache --library-path "$HERE/lib" "$HERE/python3" "$HERE/usr/bin/compactgui-linux" "$@"
EOF
chmod +x "$APPDIR/AppRun"
ARCH=$ARCH appimagetool --no-appstream "$APPDIR" "dist/CompactGUI-Linux-$VERSION-$ARCH.AppImage"
