import ctypes
import os
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import GLib  # noqa: E402

if config := os.environ.pop("CGUI_CONFIG_HOME", None):
    # AppImage: AppRun points GTK at a stand-in, because CSS in ~/.config/gtk-4.0 is made for the
    # system's GTK and can turn the bundled one unreadable. GLib remembers it; all else gets the real one.
    GLib.get_user_config_dir()
    os.environ["XDG_CONFIG_HOME"] = config
from gi.repository import Adw, Gdk, Gio, Gtk  # noqa: E402

from . import APP_ID, APP_NAME, REPO, VERSION, i18n, integration, model, store  # noqa: E402
from .database_page import DatabasePage  # noqa: E402
from .engine import MODES  # noqa: E402
from .folders_page import FoldersPage  # noqa: E402
from .i18n import _, ngettext  # noqa: E402
from .steam_page import SteamPage  # noqa: E402
from .watch_page import WatchPage  # noqa: E402
from .widgets import mode_name, size  # noqa: E402

LICENSE_NOTE = "Copyright © 2026 Oğuzhan Arslan"


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        width, height = app.store["window"]
        super().__init__(application=app, title=APP_NAME, default_width=width, default_height=height,
                         width_request=360, height_request=420)
        self.app = app
        self.stack = Adw.ViewStack()
        self.folders = FoldersPage(self, app.controller)
        self.steam = SteamPage(self, app.controller)
        self.database = DatabasePage(self)
        self.pages = {}
        for name, title, icon, child in (
                ("folders", _("Folders"), "folder-symbolic", self.folders),
                ("steam", _("Steam Library"), "applications-games-symbolic", self.steam),
                ("watched", _("Watched"), "view-refresh-symbolic", WatchPage(self, app.controller)),
                ("database", _("Community"), "system-users-symbolic", self.database)):
            self.pages[name] = self.stack.add_titled_with_icon(child, name, title, icon)

        menu = Gio.Menu()
        menu.append(_("Preferences"), "app.preferences")
        menu.append(_("About CompactGUI Linux"), "app.about")
        menu.append(_("Quit"), "app.quit")
        header = Adw.HeaderBar(title_widget=Adw.ViewSwitcher(stack=self.stack, policy=Adw.ViewSwitcherPolicy.WIDE))
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, primary=True,
                                       tooltip_text=_("Main menu")))
        bottom = Adw.ViewSwitcherBar(stack=self.stack)
        view = Adw.ToolbarView(content=self.stack)
        view.add_top_bar(header)
        view.add_bottom_bar(bottom)
        self.toasts = Adw.ToastOverlay(child=view)
        self.set_content(self.toasts)

        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 760sp"))
        narrow.add_setter(header, "title-widget", Adw.WindowTitle(title=APP_NAME))
        narrow.add_setter(bottom, "reveal", True)
        narrow.add_setter(self.folders.split, "collapsed", True)
        self.add_breakpoint(narrow)
        self.apply_tabs()
        self.connect("close-request", self._close)

    def apply_tabs(self):
        self.pages["steam"].set_visible(not self.app.store["hide_steam"])
        self.pages["database"].set_visible(not self.app.store["hide_database"])

    def show_page(self, name):
        self.stack.set_visible_child_name(name)

    def toast(self, text, action=None, handler=None):
        toast = Adw.Toast(title=GLib.markup_escape_text(text), timeout=0 if handler else 3)
        if handler:
            toast.set_button_label(action)
            toast.connect("button-clicked", lambda *_a: handler())
        self.toasts.add_toast(toast)

    def preferences(self, page=None):
        dialog = Preferences(self)
        if page:
            dialog.set_visible_page_name(page)
        dialog.present(self)

    def _close(self, *_args):
        if not self.is_maximized():
            self.app.store["window"] = list(self.get_default_size())
        return self.app.window_closed()


class Preferences(Adw.PreferencesDialog):
    def __init__(self, window):
        super().__init__(search_enabled=True)
        self.window, self.store = window, window.app.store

        general = self._page("general", _("General"), "preferences-system-symbolic")
        group = self._group(general)
        codes = [""] + list(i18n.LANGUAGES)
        self._combo(group, _("Language"), [_("System language")] + list(i18n.LANGUAGES.values()), codes, "language",
                    self._language)
        self._switch(group, "check_updates", _("Check for new versions"), _("Asks GitHub once at every start"))
        self._switch(group, "file_manager", _("Add to the file manager menu"),
                     _("Right-click entry in GNOME Files (under Scripts), Dolphin, Nemo and Caja"), self._file_manager)
        group = self._group(general, _("Tabs"))
        self._switch(group, "hide_steam", _("Hide Steam Library"), then=lambda _v: window.apply_tabs())
        self._switch(group, "hide_database", _("Hide Community"), then=lambda _v: window.apply_tabs())

        compression = self._page("compression", _("Compression"), "drive-harddisk-symbolic")
        group = self._group(compression, _("Defaults for new folders"))
        self._combo(group, _("Compression"), [mode_name(m) for m in MODES], list(MODES), "mode")
        self._switch(group, "skip_known", _("Skip compressed file types"))
        self._switch(group, "skip_smart", _("Skip files that do not shrink"))
        self._switch(group, "skip_shared", _("Skip files shared with snapshots or copies"))
        self._switch(group, "dedupe", _("Store identical files once"))
        self._switch(group, "keep_new", _("Compress new files automatically"))
        self._switch(group, "watch", _("Watch this folder"))
        group = self._group(compression, _("Performance and safety"))
        self._spin(group, "threads", _("Files processed at once"),
                   _("0 chooses automatically: 1 on hard disks, up to 4 on SSDs"), 0, os.cpu_count() or 1)
        self._switch(group, "ignore_space", _("Work even when space is low"),
                     _("Btrfs writes the new copy before it frees the old one"))
        group = self._group(compression, _("Compressed file types"), _("Skipped in every folder unless you say otherwise there."))
        entry = Adw.EntryRow(title=_("Separate with spaces"), text=" ".join(self.store["global_skip"]), show_apply_button=True)
        entry.connect("apply", lambda e: self._save("global_skip", e.get_text().split()))
        group.add(entry)
        reset = Adw.ActionRow(title=_("Restore the original list"), activatable=True)
        reset.connect("activated", lambda *_a: (entry.set_text(" ".join(store.DEFAULTS["global_skip"])),
                                                self._save("global_skip", list(store.DEFAULTS["global_skip"]))))
        group.add(reset)

        background = self._page("background", _("Background"), "view-refresh-symbolic")
        group = self._group(background, _("Watched folders"),
                            _("Changed files are compressed again with the mode the folder already uses."))
        self.schedule = []
        self._combo(group, _("Run"), [_("Never"), _("While I am away"), _("On a schedule"),
                                      _("On a schedule, once I am away")],
                    ["never", "idle", "schedule", "schedule_idle"], "background", self._background)
        self.schedule.append(self._spin(group, "every_days", _("Every … days"), "", 1, 60))
        time_row = Adw.ActionRow(title=_("At"))
        minute = self.store["at_minute"]
        hours = Gtk.SpinButton.new_with_range(0, 23, 1)
        minutes = Gtk.SpinButton.new_with_range(0, 59, 1)
        for spin, value, name in ((hours, minute // 60, _("Hour")), (minutes, minute % 60, _("Minute"))):
            spin.set_value(value)
            spin.set_wrap(True)
            spin.set_valign(Gtk.Align.CENTER)
            spin.set_tooltip_text(name)
            spin.connect("value-changed", lambda *_a: self._save(
                "at_minute", hours.get_value_as_int() * 60 + minutes.get_value_as_int()))
            time_row.add_suffix(spin)
        group.add(time_row)
        self.schedule.append(time_row)
        group = self._group(background)
        self._switch(group, "autostart", _("Start at login"), _("Runs hidden and watches your folders"),
                     lambda v: self._try(integration.set_autostart, v))
        self._switch(group, "notify", _("Notify when finished"))
        self._show_schedule()

    def _page(self, name, title, icon):
        page = Adw.PreferencesPage(name=name, title=title, icon_name=icon)
        self.add(page)
        return page

    def _group(self, page, title="", description=""):
        group = Adw.PreferencesGroup(title=title, description=description)
        page.add(group)
        return group

    def _save(self, key, value):
        self.store[key] = value
        self.window.app.controller.emit("records-changed")

    def _switch(self, group, key, title, subtitle="", then=None):
        row = Adw.SwitchRow(title=title, subtitle=subtitle, active=self.store[key])

        def changed(*_a):
            self._save(key, row.get_active())
            if then:
                then(row.get_active())
        row.connect("notify::active", changed)
        group.add(row)
        return row

    def _spin(self, group, key, title, subtitle, low, high):
        row = Adw.SpinRow.new_with_range(low, high, 1)
        row.set_title(title)
        row.set_subtitle(subtitle)
        row.set_value(self.store[key])
        row.connect("notify::value", lambda *_a: self._save(key, int(row.get_value())))
        group.add(row)
        return row

    def _combo(self, group, title, names, values, key, then=None):
        row = Adw.ComboRow(title=title, model=Gtk.StringList.new(names))
        row.set_selected(values.index(self.store[key]) if self.store[key] in values else 0)

        def changed(*_a):
            self._save(key, values[row.get_selected()])
            if then:
                then()
        row.connect("notify::selected", changed)
        group.add(row)

    def _try(self, action, *args):
        try:
            action(*args)
        except OSError as e:
            self.add_toast(Adw.Toast(title=GLib.markup_escape_text(str(e))))

    def _file_manager(self, enabled):
        self._try(integration.set_file_manager, enabled, _("Compress with CompactGUI Linux"))

    def _language(self):
        self.add_toast(Adw.Toast(title=_("Restart the program to change the language")))

    def _background(self):
        self._save("last_scheduled", int(GLib.get_real_time() / 1e6))
        self._show_schedule()

    def _show_schedule(self):
        for row in self.schedule:
            row.set_visible("schedule" in self.store["background"])


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.window = None
        self.cookie = 0
        self.held = False

    def do_startup(self):
        Adw.Application.do_startup(self)
        if locale_dir := os.environ.get("CGUI_GTK_LOCALE"):  # AppImage: GTK's own strings
            for domain in (b"gtk40", b"libadwaita"):
                ctypes.CDLL(None).bindtextdomain(domain, locale_dir.encode())
        GLib.set_application_name(APP_NAME)
        Gtk.Window.set_default_icon_name(APP_ID)
        icons = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "icons")
        if os.path.isdir(icons):
            Gtk.IconTheme.get_for_display(Gdk.Display.get_default()).add_search_path(icons)
        css = Gtk.CssProvider()
        css.load_from_path(os.path.join(os.path.dirname(__file__), "style.css"))
        # Above the user's own theme, which would otherwise strip the padding of our cards.
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        self.store = store.Store()
        self.controller = model.Controller(self.store)
        self.controller.connect("busy-changed", lambda *_a: self._busy_changed())
        self.controller.connect("finished", self._finished)
        for name, handler, keys in (
                ("preferences", lambda: self.window.preferences(), ["<Ctrl>comma"]),
                ("about", self._about, []),
                ("add", lambda: self.window.folders.add(), ["<Ctrl>o"]),
                ("show", self.activate, []),
                ("quit", self._quit, ["<Ctrl>q"])):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", lambda _a, _p, h=handler: h())
            self.add_action(action)
            self.set_accels_for_action("app." + name, keys)
        if self.store["check_updates"]:
            threading.Thread(target=self._check_updates, daemon=True).start()

    def do_command_line(self, line):
        args = line.get_arguments()[1:]
        if "--background" in args:
            if not self.window and self._needed():
                self._hold()
            return 0
        self.activate()
        if "--self-test" in args:  # used by the package tests: open the window, then leave
            GLib.timeout_add_seconds(3, lambda: (print("self-test ok", flush=True), self._quit())[1])
        for arg in args:
            path = line.create_file_for_arg(arg).get_path()
            if path and not arg.startswith("--"):
                self.window.folders.open(path if os.path.isdir(path) else os.path.dirname(path))
        return 0

    def do_activate(self):
        if not self.window:
            self.window = Window(self)
        self.window.present()

    def _hold(self):
        if not self.held:
            self.held = True
            self.hold()

    def _needed(self):
        return self.controller.busy or (self.store["background"] != "never" and bool(self.store.watched()))

    def window_closed(self):
        """True keeps the program running without a window."""
        if not self._needed():
            self._quit()
            return False
        self._hold()
        self.window.set_visible(False)
        self._notify("background", _("Still running in the background"),
                     _("Finishing the current work.") if self.controller.busy else
                     _("Your watched folders are kept compressed. Use Quit in the menu to stop."))
        return True

    def _busy_changed(self):
        busy = self.controller.active is not None
        if busy and not self.cookie:
            self.cookie = self.inhibit(self.window, Gtk.ApplicationInhibitFlags.SUSPEND, _("Compressing"))
        elif not busy and self.cookie:
            self.uninhibit(self.cookie)
            self.cookie = 0

    def _finished(self, _controller, folder):
        visible = self.window and self.window.is_active()
        report = folder.report
        if not visible and self.store["notify"] and not report.cancelled:
            gained = folder.before - folder.analysis.disk()
            text = _("Not enough free space") if report.no_space else \
                _("Uncompressed") if folder.target is None else \
                _("{0} freed.").format(size(gained)) if gained > 0 else _("No additional space was freed.")
            self._notify("finished", folder.name, text)
        if self.held and not (self.window and self.window.get_visible()) and not self._needed():
            self._quit()

    def _notify(self, key, title, body):
        note = Gio.Notification.new(title)
        note.set_body(body)
        note.set_default_action("app.show")
        self.send_notification(key, note)

    def _check_updates(self):
        if tag := store.newer_version():
            GLib.idle_add(self._offer_update, tag)

    def _offer_update(self, tag):
        if self.window:
            self.window.toast(_("Version {0} is available").format(tag.lstrip("v")), _("View"), lambda: Gtk.UriLauncher.new(
                f"https://github.com/{REPO}/releases/latest").launch(self.window, None, None))

    def _about(self):
        about = Adw.AboutDialog(
            application_name=APP_NAME, application_icon=APP_ID, version=VERSION, developer_name="Oğuzhan Arslan",
            developers=["Oğuzhan Arslan https://github.com/oguzhan-ozi"], copyright=LICENSE_NOTE,
            license_type=Gtk.License.GPL_3_0_ONLY, website="https://github.com/oguzhan-ozi",
            issue_url=f"https://github.com/{REPO}/issues")
        about.add_acknowledgement_section(_("Based on the idea of"), ["CompactGUI (IridiumIO) https://github.com/IridiumIO/CompactGUI"])
        about.present(self.window)

    def _quit(self):
        if self.window:
            self.window.set_visible(False)
            self.window.steam.close()
        self.controller.shutdown()
        self.quit()


def run(argv):
    return App().run(argv)
