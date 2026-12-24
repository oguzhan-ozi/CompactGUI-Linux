"""Community page: results people reported with CompactGUI on Windows."""
import threading

from gi.repository import Adw, Gio, GLib, GObject, Gtk

from . import store
from .i18n import _
from .widgets import box, button, label, percent

COLUMNS = ("XPRESS4K", "XPRESS8K", "XPRESS16K", "LZX")


class Result(GObject.Object):
    def __init__(self, name, appid, saved, count):
        super().__init__()
        self.name, self.appid, self.saved, self.count = name, appid, saved, count
        self.key = f"{name} {appid}".casefold()


class DatabasePage(Adw.Bin):
    def __init__(self, window):
        super().__init__()
        self.loaded = False
        self.items = Gio.ListStore(item_type=Result)
        self.filter = Gtk.CustomFilter.new(lambda item, *_a: self.query in item.key)
        self.query = ""
        filtered = Gtk.FilterListModel(model=self.items, filter=self.filter, incremental=True)
        self.view = Gtk.ColumnView(css_classes=["data-table"], show_row_separators=True)
        self._column(_("Game"), lambda r: r.name, lambda r: r.name.casefold(), expand=True)
        for i, name in enumerate(COLUMNS):
            self._column(name, lambda r, i=i: "–" if r.saved[i] is None else percent(r.saved[i]),
                         lambda r, i=i: -1 if r.saved[i] is None else r.saved[i], xalign=1.0)
        self._column(_("Reports"), lambda r: str(r.count), lambda r: r.count, xalign=1.0)
        self.view.set_model(Gtk.NoSelection(model=Gtk.SortListModel(model=filtered, sorter=self.view.get_sorter())))

        search = Gtk.SearchEntry(placeholder_text=_("Search by game name or Steam ID"), hexpand=True)
        search.connect("search-changed", self._search)
        note = label(_("How much games shrank for people using CompactGUI on Windows. ZSTD on Btrfs usually saves as "
                       "much as LZX or more."), "dim-label", wrap=True)
        table = box(search, note, Gtk.ScrolledWindow(child=self.view, vexpand=True, css_classes=["card"]), spacing=12,
                    margin_top=18, margin_bottom=18, margin_start=18, margin_end=18)
        self.stack = Gtk.Stack()
        self.stack.add_named(Gtk.Spinner(spinning=True, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER,
                                         width_request=32, height_request=32), "loading")
        self.stack.add_named(Adw.Clamp(child=table, maximum_size=1000), "table")
        self.stack.add_named(Adw.StatusPage(
            icon_name="network-offline-symbolic", title=_("Results could not be loaded"),
            description=_("Check your internet connection and try again."),
            child=button(_("Try Again"), self.load, "pill", halign=Gtk.Align.CENTER)), "error")
        self.set_child(self.stack)
        self.connect("map", lambda *_a: self.loaded or self.load())

    def _column(self, title, text, key, expand=False, xalign=0.0):
        factory = Gtk.SignalListItemFactory()
        factory.connect("setup", lambda _f, item: item.set_child(label("", xalign=xalign)))
        factory.connect("bind", lambda _f, item: item.get_child().set_label(text(item.get_item())))
        column = Gtk.ColumnViewColumn(title=title, factory=factory, expand=expand)
        column.set_sorter(Gtk.CustomSorter.new(lambda a, b, *_a: (key(a) > key(b)) - (key(a) < key(b))))
        self.view.append_column(column)

    def _search(self, entry):
        self.query = entry.get_text().strip().casefold()
        self.filter.changed(Gtk.FilterChange.DIFFERENT)

    def load(self):
        self.loaded = True
        self.stack.set_visible_child_name("loading")

        def work():
            try:
                rows = store.load_database()
            except (OSError, ValueError):
                rows = None
            GLib.idle_add(done, rows)

        def done(rows):
            if rows is None:
                self.stack.set_visible_child_name("error")
                return
            self.items.splice(0, len(self.items), [Result(*r) for r in rows])
            self.stack.set_visible_child_name("table")

        threading.Thread(target=work, daemon=True).start()
