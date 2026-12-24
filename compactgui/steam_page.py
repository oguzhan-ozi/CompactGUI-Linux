"""Steam Library page: every installed game with its savings and a recommended action."""
import threading
from concurrent.futures import ThreadPoolExecutor

from gi.repository import Adw, GLib, Gtk

from . import engine, model, steam
from .i18n import _, ngettext
from .widgets import ERRORS, box, button, label, mode_name, percent, size


class SteamPage(Adw.Bin):
    def __init__(self, window, controller, finder=steam.games):
        super().__init__()
        self.window, self.controller, self.finder = window, controller, finder
        self.rows, self.loaded = [], False
        self._stop = threading.Event()
        self._pool = ThreadPoolExecutor(1)

        self.search = Gtk.SearchEntry(placeholder_text=_("Search games"), hexpand=True)
        self.search.connect("search-changed", lambda *_a: self.list.invalidate_filter())
        self.filter = Gtk.DropDown.new_from_strings([_("All games"), _("Worth compressing"), _("Compressed")])
        self.filter.connect("notify::selected", lambda *_a: self.list.invalidate_filter())
        self.sort = Gtk.DropDown.new_from_strings([_("Name"), _("Size"), _("Possible savings")])
        self.sort.connect("notify::selected", lambda *_a: self.list.invalidate_sort())
        self.sort.set_tooltip_text(_("Sort by"))
        self.filter.set_tooltip_text(_("Show"))
        tools = box(self.search, self.filter, self.sort,
                    button(_("Reload"), self.load, icon="view-refresh-symbolic"), vertical=False, spacing=8)
        self.summary = label("", "dim-label")
        self.list = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE,
                                valign=Gtk.Align.START)
        self.list.set_filter_func(self._visible)
        self.list.set_sort_func(self._order)
        self.list.set_placeholder(label(_("No games match."), "dim-label", xalign=0.5, margin_top=24, margin_bottom=24))
        content = box(tools, self.summary, self.list, spacing=12, margin_top=18, margin_bottom=24, margin_start=18,
                      margin_end=18)
        self.bar = Gtk.ActionBar(revealed=False)
        self.chosen = label("")
        self.bar.pack_start(self.chosen)
        self.bar.pack_end(button(_("Compress Selected"), self._compress_selected, "suggested-action"))
        view = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=Adw.Clamp(child=content, maximum_size=900),
                                                          hscrollbar_policy=Gtk.PolicyType.NEVER))
        view.add_bottom_bar(self.bar)
        self.stack = Gtk.Stack()
        self.stack.add_named(view, "games")
        self.stack.add_named(Adw.StatusPage(
            icon_name="applications-games-symbolic", title=_("No Steam games found"),
            description=_("Games installed with Steam, including the Flatpak and Snap versions, appear here. "
                          "Add other games as folders."),
            child=button(_("Reload"), self.load, "pill", halign=Gtk.Align.CENTER)), "empty")
        self.set_child(self.stack)
        self.connect("map", lambda *_a: self.loaded or self.load())
        controller.connect("finished", lambda _c, f: self._finished(f))

    def load(self):
        self.loaded = True
        self._stop.set()
        self._stop = threading.Event()
        self.list.remove_all()
        self.rows = [GameRow(self, g) for g in self.finder()]
        for row in self.rows:
            self.list.append(row)
        self.stack.set_visible_child_name("games" if self.rows else "empty")
        self.refresh()
        for row in self.rows:
            self._pool.submit(self._scan, row, self._stop)

    def _scan(self, row, stop):
        if stop.is_set():
            return
        try:
            result = engine.analyse(row.game.path, self.controller.store.history(row.game.path), samples=100, cancel=stop)
        except engine.Cancelled:
            return
        except engine.FolderError as e:
            result = ERRORS[e.code]()
        except OSError as e:
            result = e.strerror or str(e)
        GLib.idle_add(row.set_result, result)

    def close(self):
        self._stop.set()
        self._pool.shutdown(wait=True, cancel_futures=True)

    def _finished(self, folder):
        for row in self.rows:
            if row.game.path == folder.path and folder.analysis:
                row.set_result(folder.analysis)

    def _visible(self, row):
        wanted = self.filter.get_selected()
        if wanted == 1 and not row.mode or wanted == 2 and row.saved < 0.02 * row.total:
            return False
        return self.search.get_text().strip().casefold() in f"{row.game.name} {row.game.appid}".casefold()

    def _order(self, a, b):
        key = (lambda r: r.game.name.casefold(), lambda r: -r.total, lambda r: -r.gain)[self.sort.get_selected()]
        return (key(a) > key(b)) - (key(a) < key(b))

    def refresh(self):
        done = [r for r in self.rows if r.analysis]
        text = ngettext("{0} game", "{0} games", len(self.rows)).format(len(self.rows))
        if done:
            text += " · " + _("{0} saved").format(size(sum(r.saved for r in done))) \
                + " · " + _("{0} more possible").format(size(sum(r.gain for r in done)))
        if any(not r.ready for r in self.rows):
            text += " · " + _("Analysing…")
        self.summary.set_label(text)
        self.list.invalidate_filter()
        self.list.invalidate_sort()
        n = sum(r.check.get_active() for r in self.rows)
        self.bar.set_revealed(n > 0)
        self.chosen.set_label(ngettext("{0} game selected", "{0} games selected", n).format(n))

    def open(self, row, start=False):
        folder = self.controller.add(row.game.path, name=row.game.name, appid=row.game.appid, cover=row.game.cover)
        if row.analysis and folder.state == model.ANALYSING and not folder.analysis:
            folder.analysis = row.analysis  # already measured here
            folder.update(model.READY)
        if start:
            folder.options["mode"] = row.mode
            self.controller.start(folder, row.mode)
            row.refresh()
        else:
            self.window.folders.show(folder)

    def _compress_selected(self):
        for row in self.rows:
            if row.check.get_active():
                row.check.set_active(False)
                self.open(row, start=True)
        self.window.show_page("folders")


class GameRow(Adw.ActionRow):
    def __init__(self, page, game):
        super().__init__(title=GLib.markup_escape_text(game.name), subtitle=_("Analysing…"), activatable=True)
        self.page, self.game = page, game
        self.analysis, self.mode, self.ready = None, None, False
        self.total = self.saved = self.gain = 0
        self.check = Gtk.CheckButton(valign=Gtk.Align.CENTER, sensitive=False)
        self.check.update_property([Gtk.AccessibleProperty.LABEL], [_("Select {0}").format(game.name)])
        self.check.connect("toggled", lambda *_a: page.refresh())
        if game.cover:
            cover = Gtk.Picture.new_for_filename(game.cover)
            cover.set_content_fit(Gtk.ContentFit.COVER)
        else:
            cover = Gtk.Image(icon_name="applications-games-symbolic")
        cover.set_size_request(92, 43)
        cover.set_overflow(Gtk.Overflow.HIDDEN)
        cover.add_css_class("cover")
        cover.set_margin_top(6)
        cover.set_margin_bottom(6)
        self.add_prefix(cover)
        self.add_prefix(self.check)
        self.action = button("", lambda: page.open(self, start=True), visible=False)
        self.add_suffix(self.action)
        self.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        self.connect("activated", lambda *_a: page.open(self))

    def set_result(self, result):
        self.ready = True
        if isinstance(result, engine.Analysis):
            self.analysis = result
            self.total = result.total
            self.saved = result.total - result.disk()
            self.mode = None if self.game.busy else result.recommended()
            self.gain = result.disk() - result.disk(self.mode) if self.mode else 0
            text = _("{0} on disk").format(size(self.total - self.saved))
            if self.saved > 0.02 * self.total:
                text += " · " + _("{0} saved ({1})").format(size(self.saved), percent(self.saved / self.total))
            if self.game.busy:
                text += " · " + _("Steam is updating it")
            elif not self.mode:
                text += " · " + _("Nothing more to gain")
            else:
                text += " · " + _("{0} more possible with {1}").format(size(self.gain), mode_name(self.mode))
            self.set_subtitle(text)
        else:
            self.set_subtitle(GLib.markup_escape_text(result))
        self.refresh()
        self.page.refresh()

    def refresh(self):
        folder = self.page.controller.find(self.game.path)
        busy = bool(folder and folder.state in (model.WAITING, model.WORKING))
        self.action.set_visible(bool(self.mode))
        self.check.set_sensitive(bool(self.mode) and not busy)
        self.action.set_sensitive(not busy)
        if self.mode:
            self.action.set_label(_("In the queue") if busy else _("Compress"))
