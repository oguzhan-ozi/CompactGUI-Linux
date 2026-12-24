#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' compactgui/__init__.py)
STAGE=$PWD/build/rpm-stage
rm -rf "$STAGE" build/rpm && mkdir -p build/rpm dist
umask 022
make install DESTDIR="$STAGE" PREFIX=/usr
rpmbuild -bb --define "_topdir $PWD/build/rpm" --define "ver $VERSION" --define "stage $STAGE" \
  --define "_rpmdir $PWD/dist" --define "_rpmfilename compactgui-linux-%{ver}-1.noarch.rpm" packaging/compactgui-linux.spec
