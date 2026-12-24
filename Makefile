PREFIX ?= /usr
DESTDIR ?=
ID = io.github.oguzhan_ozi.CompactGUILinux
APPDATA = $(DESTDIR)$(PREFIX)/share/compactgui-linux
LANGS = $(basename $(notdir $(wildcard po/*.po)))

all: $(LANGS:%=compactgui/locale/%/LC_MESSAGES/compactgui.mo)

compactgui/locale/%/LC_MESSAGES/compactgui.mo: po/%.po
	mkdir -p $(@D)
	msgfmt --check-format -o $@ $<

pot:
	xgettext -L Python -k_ -kngettext:1,2 --from-code=UTF-8 --no-location -o po/compactgui.pot compactgui/*.py

check: all pot
	for f in po/*.po; do msgcmp $$f po/compactgui.pot || exit 1; done
	python3 -m unittest discover -v -s tests

install: all
	install -d $(APPDATA)/compactgui $(DESTDIR)$(PREFIX)/bin
	install -m644 compactgui/*.py compactgui/*.css $(APPDATA)/compactgui/
	cp -r --no-preserve=ownership compactgui/locale $(APPDATA)/compactgui/
	sed '1s|.*|#!/usr/bin/python3|' compactgui-linux > $(DESTDIR)$(PREFIX)/bin/compactgui-linux
	chmod 755 $(DESTDIR)$(PREFIX)/bin/compactgui-linux
	install -Dm644 data/$(ID).desktop $(DESTDIR)$(PREFIX)/share/applications/$(ID).desktop
	install -Dm644 data/$(ID).metainfo.xml $(DESTDIR)$(PREFIX)/share/metainfo/$(ID).metainfo.xml
	install -Dm644 data/icons/hicolor/scalable/apps/$(ID).svg $(DESTDIR)$(PREFIX)/share/icons/hicolor/scalable/apps/$(ID).svg

uninstall:
	rm -rf $(APPDATA) $(DESTDIR)$(PREFIX)/bin/compactgui-linux
	rm -f $(DESTDIR)$(PREFIX)/share/applications/$(ID).desktop $(DESTDIR)$(PREFIX)/share/metainfo/$(ID).metainfo.xml \
	      $(DESTDIR)$(PREFIX)/share/icons/hicolor/scalable/apps/$(ID).svg

.PHONY: all pot check install uninstall
