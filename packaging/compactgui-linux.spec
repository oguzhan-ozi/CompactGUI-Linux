%global debug_package %{nil}
%define _binary_payload w19.zstdio
%define __brp_python_bytecompile %{nil}
Name:      compactgui-linux
Version:   %{ver}
Release:   1
Summary:   Make games and folders smaller with Btrfs compression
License:   GPL-3.0-only
URL:       https://github.com/oguzhan-ozi/CompactGUI-Linux
BuildArch: noarch
AutoReqProv: no
Requires:  python3 >= 3.10
Requires:  python3-gobject
# openSUSE splits the introspection data from the libraries
%define suse (openSUSE-release or Leap-release or libzypp)
Requires:  (typelib-1_0-Gtk-4_0 >= 4.12 if %{suse} else gtk4 >= 4.12)
Requires:  (typelib-1_0-Adw-1 >= 1.5 if %{suse} else libadwaita >= 1.5)
Requires:  (libzstd or libzstd1)

%description
Compresses games, programs and folders transparently on Btrfs drives, without
administrator rights. Shows the savings of every mode in advance, lists Steam
games and keeps watched folders compressed after updates.

%install
cp -a %{stage}/. %{buildroot}/

%files
%{_bindir}/compactgui-linux
%{_datadir}/compactgui-linux
%{_datadir}/applications/*.desktop
%{_datadir}/metainfo/*.xml
%{_datadir}/icons/hicolor/scalable/apps/*.svg
