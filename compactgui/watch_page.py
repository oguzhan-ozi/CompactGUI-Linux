"""Watched page: compressed folders that are kept compressed after updates."""
import os

from gi.repository import Adw, GLib, Gtk

from . import model
from .i18n import _, ngettext
from .widgets import box, button, label, mode_name, size, when


class WatchPage(Adw.Bin):
    def __init__(self, window, controller):
        super().__init__()
        self.window, self.controller = window, controller
        self.total = label("", "big-number")
        self.state = label("", "dim-label", wrap=True)
        self.check_button = button(_("Check Now"), controller.check)
        self.run_button = button(_("Compress Changes"), lambda: controller.recompress_changed(everything=True),
                                 "suggested-action")
        self.stop_button = button(_("Stop"), self._stop)
        self.list = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        head = box(box(self.total, label(_("saved in watched folders"), "dim-label"), spacing=0, hexpand=True),
                   self.stop_button, self.check_button, self.run_button, vertical=False, spacing=8)
        settings = button(_("Background Settings"), lambda: window.preferences("background"), "flat",
                          halign=Gtk.Align.START)
        content = box(head, self.list, self.state, settings, spacing=18, margin_top=18, margin_bottom=24,
                      margin_start=18, margin_end=18)
        self.stack = Gtk.Stack()
        self.stack.add_named(Gtk.ScrolledWindow(child=Adw.Clamp(child=content, maximum_size=760),
                                                hscrollbar_policy=Gtk.PolicyType.NEVER), "list")
        self.stack.add_named(Adw.StatusPage(
            icon_name="view-refresh-symbolic", title=_("Nothing is watched yet"),
            description=_("Turn on “Watch this folder” before compressing. Game updates then get compressed again "
                          "while you are away.")), "empty")
        self.set_child(self.stack)
        for signal in ("records-changed", "busy-changed"):
            controller.connect(signal, lambda *_a: self.rebuild())
        self.connect("map", lambda *_a: controller.check())
        self.rebuild()

    def _stop(self):
        if self.controller.active:
            self.controller.cancel(self.controller.active)

    def rebuild(self):
        c = self.controller
        watched = c.store.watched()
        self.stack.set_visible_child_name("list" if watched else "empty")
        self.total.set_label(size(sum(r.get("before", 0) - r.get("after", 0) for r in watched.values())))
        self.list.remove_all()
        for path, r in sorted(watched.items(), key=lambda item: item[1]["name"].casefold()):
            row = Adw.ActionRow(title=GLib.markup_escape_text(r["name"]), tooltip_text=path)
            changed, amount, _newest = c.checked.get(path, (0, 0, 0))
            if c.active and c.active.path == path:
                text = _("Working…")
            elif not os.path.isdir(path):
                text = _("Drive or folder not available")
            else:
                text = " · ".join((_("{0} saved").format(size(r.get("before", 0) - r.get("after", 0))),
                                   mode_name(r["mode"]), when(r["stamp"])))
                if changed:
                    text += "\n" + ngettext("{0} file changed since, {1}", "{0} files changed since, {1}",
                                            changed).format(changed, size(amount))
            row.set_subtitle(text)
            row.add_suffix(button(_("Open"), lambda p=path: self.window.folders.open(p), "flat"))
            row.add_suffix(button(_("Stop watching"), lambda p=path: c.unwatch(p), "flat", icon="user-trash-symbolic"))
            self.list.append(row)
        self.run_button.set_sensitive(any(v[0] for v in c.checked.values()) and not c.busy)
        self.check_button.set_sensitive(not c.busy)
        self.stop_button.set_visible(bool(c.active and c.active.quiet))
        self.state.set_label(self._schedule())

    def _schedule(self):
        s = self.controller.store
        if s["background"] == "never":
            return _("Background compression is off.")
        if s["background"] == "idle":
            return _("Runs when you have been away for 5 minutes and pauses when you return.")
        due = when(model.next_run(s["last_scheduled"], s["every_days"], s["at_minute"]))
        return _("Next run: {0}").format(due) if s["background"] == "schedule" else \
            _("Next run: {0}, once you are away").format(due)
