"""Folders page: the list on the left, details and actions of one folder on the right."""
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango

from . import model
from .engine import MODES
from .i18n import _, ngettext
from .widgets import ERRORS, MODE_HINTS, box, button, choose_folder, clear, duration, home_path, label, mode_name, percent, size


def status_text(f):
    if f.state == model.ANALYSING:
        return _("Analysing…")
    if f.state == model.WAITING:
        return _("Waiting")
    if f.state == model.WORKING:
        if not f.job:
            return _("Finishing…")
        return _("Paused") if f.job.paused else percent(f.job.fraction)
    if f.state == model.ERROR:
        return _("Cannot be compressed")
    disk = f.analysis.disk()
    return _("{0} saved").format(size(f.analysis.total - disk)) if f.analysis.total - disk > 0.01 * f.analysis.total \
        else _("Not compressed")


class FoldersPage(Adw.Bin):
    def __init__(self, window, controller):
        super().__init__()
        self.window, self.controller = window, controller
        self.rows = {}

        self.list = Gtk.ListBox(css_classes=["navigation-sidebar"], selection_mode=Gtk.SelectionMode.BROWSE)
        self.list.connect("row-selected", self._selected)
        self.list.connect("row-activated", lambda *_a: self.split.set_show_content(True))
        self.compress_all = button(_("Compress All"), self._compress_all, "suggested-action", hexpand=True)
        bottom = box(button(_("Add Folder"), self.add, icon="list-add-symbolic"), self.compress_all,
                     vertical=False, margin_top=6, margin_bottom=6, margin_start=6, margin_end=6)
        side = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=self.list, vexpand=True,
                                                          hscrollbar_policy=Gtk.PolicyType.NEVER))
        side.add_bottom_bar(bottom)

        self.detail = Adw.Bin()
        self.back = Adw.HeaderBar(show_title=False, show_end_title_buttons=False, show_start_title_buttons=False,
                                  visible=False)
        content = Adw.ToolbarView(content=self.detail)
        content.add_top_bar(self.back)
        self.split = Adw.NavigationSplitView(
            sidebar=Adw.NavigationPage(title=_("Folders"), child=side),
            content=Adw.NavigationPage(title=_("Folder"), child=content),
            min_sidebar_width=220, max_sidebar_width=300)
        self.split.connect("notify::collapsed", lambda s, _p: self.back.set_visible(s.get_collapsed()))

        empty = Adw.StatusPage(
            icon_name="folder-symbolic", title=_("Make folders smaller"),
            description=_("Games and programs keep working exactly as before, they just take up less space. "
                          "Drop a folder here or choose one."),
            child=button(_("Choose Folder"), self.add, "suggested-action", "pill", halign=Gtk.Align.CENTER))
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.stack.add_named(empty, "empty")
        self.stack.add_named(self.split, "folders")
        self.set_child(self.stack)

        drop = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        drop.connect("drop", self._dropped)
        self.add_controller(drop)
        controller.connect("folders-changed", lambda *_a: self.rebuild())
        controller.connect("busy-changed", lambda *_a: self._refresh_buttons())
        self.rebuild()

    def add(self):
        choose_folder(self.window, self.open)

    def open(self, path):
        folder = self.controller.add(path)
        self.show(folder)

    def show(self, folder):
        self.window.show_page("folders")
        self.list.select_row(self.rows[folder])
        self.split.set_show_content(True)

    def _dropped(self, _target, value, _x, _y):
        paths = [f.get_path() for f in value.get_files() if f.query_file_type(0, None) == Gio.FileType.DIRECTORY]
        for path in filter(None, paths):
            self.open(path)
        return bool(paths)

    def rebuild(self):
        current = self.list.get_selected_row()
        keep = current and current.folder
        folders = self.controller.folders
        self.list.remove_all()
        for gone in set(self.rows) - set(folders):
            gone.disconnect(self.rows[gone].handler)
        self.rows = {f: self.rows.get(f) or FolderRow(self, f) for f in folders}
        for f in folders:
            self.list.append(self.rows[f])
        self.stack.set_visible_child_name("folders" if folders else "empty")
        if folders:
            self.list.select_row(self.rows[keep if keep in self.rows else folders[-1]])
        else:
            self.detail.set_child(None)
        self._refresh_buttons()

    def _refresh_buttons(self):
        self.compress_all.set_sensitive(any(f.state == model.READY for f in self.controller.folders))

    def _selected(self, _list, row):
        if row and not (self.detail.get_child() and self.detail.get_child().folder is row.folder):
            if old := self.detail.get_child():
                old.close()
            self.detail.set_child(FolderDetail(self, row.folder))

    def _compress_all(self):
        for f in list(self.controller.folders):
            if f.state == model.READY:
                self.controller.start(f, f.options["mode"])


class FolderRow(Gtk.ListBoxRow):
    def __init__(self, page, folder):
        super().__init__()
        self.folder, self.page = folder, page
        self.status = label("", "caption", "dim-label")
        self.set_child(box(label(folder.name), self.status, spacing=2, margin_top=8, margin_bottom=8))
        self.handler = folder.connect("changed", lambda *_a: self.refresh())
        self.refresh()

    def refresh(self):
        self.status.set_label(status_text(self.folder))
        self.page._refresh_buttons()


class FolderDetail(Gtk.Box):
    def __init__(self, page, folder):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.page, self.folder, self.controller = page, folder, page.controller
        self.timer = 0
        self.body = box(spacing=18, margin_top=18, margin_bottom=24, margin_start=18, margin_end=18)
        self.append(Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER,
                                       child=Adw.Clamp(child=self.body, maximum_size=860)))
        self.actions = Gtk.ActionBar()
        self.append(self.actions)
        self.handler = folder.connect("changed", lambda *_a: self.rebuild())
        self.rebuild()

    def close(self):
        self.folder.disconnect(self.handler)
        self._stop_timer()

    def _stop_timer(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0

    def rebuild(self):
        self._stop_timer()
        clear(self.body)
        self.remove(self.actions)
        self.actions = Gtk.ActionBar()
        self.append(self.actions)
        f = self.folder
        self.body.append(self._header())
        if f.state == model.ERROR:
            text = ERRORS[f.error]() if f.error in ERRORS else f.error
            self.body.append(Adw.StatusPage(icon_name="dialog-warning-symbolic", title=_("Cannot be compressed"),
                                            description=GLib.markup_escape_text(text), vexpand=True))
            self.actions.pack_end(button(_("Try Again"), lambda: self.controller.analyse(f)))
        elif f.state == model.ANALYSING:
            spinner = Gtk.Spinner(spinning=True, width_request=32, height_request=32, margin_top=48)
            self.body.append(spinner)
            self.body.append(label(_("Measuring how well this folder compresses…"), "dim-label", xalign=0.5))
        elif f.state == model.READY:
            self._ready()
        else:
            self._working()

    def _header(self):
        f = self.folder
        names = box(label(f.name, "title-2"),
                    label(home_path(f.path), "caption", "dim-label", selectable=True), spacing=2, hexpand=True,
                    valign=Gtk.Align.CENTER)
        names.get_last_child().set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        row = box(names, vertical=False, spacing=12)
        if f.cover:
            cover = Gtk.Picture.new_for_filename(f.cover)
            cover.set_size_request(138, 64)
            cover.set_content_fit(Gtk.ContentFit.COVER)
            cover.set_overflow(Gtk.Overflow.HIDDEN)
            cover.add_css_class("cover")
            row.prepend(cover)
        menu = Gio.Menu()
        group = Gio.SimpleActionGroup()
        for name, text, handler, enabled in (
                ("open", _("Open in File Manager"), self._open_files, True),
                ("analyse", _("Analyse Again"), lambda: self.controller.analyse(f), f.state in (model.READY, model.ERROR)),
                ("apply", _("Use These Options for All Folders"), self._apply_all, f.state == model.READY),
                ("up", _("Move Up"), lambda: self.controller.move(f, -1), True),
                ("down", _("Move Down"), lambda: self.controller.move(f, 1), True),
                ("remove", _("Remove from List"), lambda: self.controller.remove(f), f.state != model.WORKING)):
            action = Gio.SimpleAction.new(name, None)
            action.set_enabled(enabled)
            action.connect("activate", lambda _a, _p, h=handler: h())
            group.add_action(action)
            menu.append(text, "folder." + name)
        more = Gtk.MenuButton(icon_name="view-more-symbolic", menu_model=menu, valign=Gtk.Align.CENTER,
                              css_classes=["flat"], tooltip_text=_("More options"))
        more.insert_action_group("folder", group)
        row.append(more)
        return row

    def _open_files(self):
        Gtk.FileLauncher.new(Gio.File.new_for_path(self.folder.path)).launch(self.page.window, None, None)

    def _apply_all(self):
        for other in self.controller.folders:
            if other is not self.folder:
                other.options = dict(self.folder.options)
                other.extra, other.keep = list(self.folder.extra), list(self.folder.keep)
                if other.analysis and other.options["mode"] not in other.analysis.usable_modes():
                    other.options["mode"] = other.analysis.usable_modes()[-1]
                other.remember()
                other.update()
        self.page.window.toast(_("Options applied to all folders"))

    # --- ready
    def _ready(self):
        f, a = self.folder, self.folder.analysis
        disk = a.disk()
        saved = a.total - disk
        if f.report:
            self._result(f.report, disk)
        bar = Gtk.ProgressBar(fraction=min(1, disk / a.total) if a.total else 0, css_classes=["size-bar"])
        bar.update_property([Gtk.AccessibleProperty.LABEL], [_("Space used on disk")])
        self.body.append(box(
            box(label(size(disk), "big-number"),
                label(_("on disk"), "dim-label", valign=Gtk.Align.BASELINE), vertical=False, spacing=8),
            bar,
            box(label(_("{0} without compression").format(size(a.total)), "dim-label", hexpand=True),
                label(_("{0} saved ({1})").format(size(saved), percent(saved / a.total)) if saved > 0.005 * a.total
                      else _("Not compressed yet"), "success" if saved > 0.005 * a.total else "dim-label"),
                vertical=False),
            spacing=8))
        outside = a.shared - a.internal
        if outside > 0.001 * a.total:
            self.body.append(self._notice(
                _("{0} is shared with snapshots or copies").format(size(outside)),
                _("Compressing shared files stores them a second time, so free space shrinks until the snapshots "
                  "or copies are gone.")))
        if a.denied:
            self.body.append(self._notice(
                ngettext("{0} item cannot be read", "{0} items cannot be read", a.denied).format(a.denied),
                _("They are left out of the numbers shown here.")))

        self.cards = {}
        # Two pairs, so the cards stand four in a row or two by two, never three and one. Mai gets its own row.
        pairs = [Gtk.Box(homogeneous=True, spacing=8), Gtk.Box(homogeneous=True, spacing=8)]
        grid = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, max_children_per_line=2,
                           column_spacing=2, row_spacing=2)
        for pair in pairs:
            grid.append(pair)
            pair.get_parent().set_focusable(False)
        first = None
        recommended = a.recommended()
        for mode in MODES:
            card = Gtk.ToggleButton(css_classes=["card", "mode-card"], group=first)
            first = first or card
            title = box(label(mode_name(mode), "heading", hexpand=True), vertical=False)
            if mode == recommended:
                title.append(label(_("Best fit"), "tag"))
            result, change = label("", "title-4"), label("", "caption")
            hint = label(MODE_HINTS[mode](), "caption", "dim-label", wrap=True, max_width_chars=16)
            card.set_child(box(title, hint, Gtk.Box(vexpand=True), result, change, spacing=4))
            if mode not in a.usable_modes():
                card.set_sensitive(False)
                hint.set_label(_("Needs Linux 6.15 or newer"))
            card.set_active(f.options["mode"] == mode)
            card.connect("toggled", self._mode_toggled, mode)
            self.cards[mode] = (result, change)
            if mode == "mai":
                mai = card
                mai.set_margin_start(3)  # lines up with the cards above
                mai.set_margin_end(3)
            else:
                pairs[len(self.cards) > 2].append(card)
        self.body.append(box(label(_("Compression"), "heading"), box(grid, mai, spacing=6), spacing=10))
        if recommended is None and a.duplicates() < 0.01 * a.total:
            self.body.append(label(_("Compressing this folder further would gain next to nothing."), "dim-label", wrap=True))

        group = Adw.PreferencesGroup(title=_("Options"))
        self.list_rows = [
            self._switch(group, "skip_known", _("Skip compressed file types"),
                         _("Videos, music, images and archives from the list in Preferences")),
            self._switch(group, "skip_smart", _("Skip files that do not shrink"),
                         _("Decided by testing samples of this folder"))]
        if a.shared:
            self._switch(group, "skip_shared", _("Skip files shared with snapshots or copies"))
        self.skip_row = Adw.ActionRow(title=_("Skipped files"), activatable=True)
        self.skip_row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        self.skip_row.connect("activated", lambda *_a: SkipDialog(self).present(self.page.window))
        group.add(self.skip_row)
        found = a.duplicates()
        self._switch(group, "dedupe", _("Store identical files once"),
                     _("About {0} of copies found. Each file still changes on its own.").format(size(found)) if found
                     else _("Each file still changes on its own"))
        self._switch(group, "keep_new", _("Compress new files automatically"),
                     _("Btrfs compresses files added later as they are written"))
        self._switch(group, "watch", _("Watch this folder"),
                     _("Compress again in the background after updates"))
        self.body.append(group)

        self.go = button(_("Compress"), lambda: self.controller.start(f, f.options["mode"]), "suggested-action")
        self.actions.pack_end(self.go)
        if any(x.encoded and not x.fixed for x in a.files):
            self.actions.pack_start(button(_("Uncompress"), lambda: self.controller.start(f, None)))
        self._refresh_estimates()

    def _notice(self, title, text):
        row = Adw.ActionRow(title=GLib.markup_escape_text(title), subtitle=GLib.markup_escape_text(text))
        row.add_prefix(Gtk.Image(icon_name="dialog-information-symbolic"))
        group = Adw.PreferencesGroup()
        group.add(row)
        return group

    def _result(self, report, disk):
        f = self.folder
        gained = f.before - disk
        if report.no_space:
            title = _("Not enough free space")
            text = _("Free up some space, or turn off this check in Preferences.")
        elif report.cancelled:
            title, text = _("Stopped"), _("Files finished so far stay as they are now.")
        elif f.target is None:
            title, text = _("Uncompressed"), _("The folder uses {0} more space.").format(size(-gained))
        elif gained > 0:
            title, text = _("Compressed"), _("{0} freed.").format(size(gained))
        else:
            title, text = _("Done"), _("No additional space was freed.")
        group = self._notice(title, text)
        if report.failures:
            n = len(report.failures)
            rows = Adw.ExpanderRow(title=ngettext("{0} file was not changed", "{0} files were not changed", n).format(n))
            for path, message in report.failures[:100]:
                rows.add_row(Adw.ActionRow(title=GLib.markup_escape_text(path.removeprefix(f.path + "/")),
                                           subtitle=GLib.markup_escape_text(message)))
            group.add(rows)
        self.body.append(group)

    def _switch(self, group, key, title, subtitle=""):
        row = Adw.SwitchRow(title=title, subtitle=subtitle, active=self.folder.options[key])
        row.connect("notify::active", self._option, key)
        group.add(row)
        return row

    def _option(self, row, _p, key):
        self.folder.options[key] = row.get_active()
        self.folder.remember()
        self.controller.emit("records-changed")
        self._refresh_estimates()

    def _mode_toggled(self, card, mode):
        if card.get_active():
            self.folder.options["mode"] = mode
            self.folder.remember()
            self._refresh_estimates()

    def _refresh_estimates(self):
        f, a = self.folder, self.folder.analysis
        now = a.disk()
        for mode, (result, change) in self.cards.items():
            estimate = f.estimate(mode)
            result.set_label("≈ " + size(estimate))
            diff = (now - estimate) / a.total if a.total else 0
            change.set_css_classes(["caption", "success" if diff > 0.005 else "dim-label"])
            change.set_label(_("{0} less").format(size(now - estimate)) if diff > 0.005 else
                             _("{0} more").format(size(estimate - now)) if diff < -0.005 else _("no change"))
        for row in self.list_rows:  # Mai judges the content itself
            row.set_sensitive(f.options["mode"] != "mai")
        skip = f.skip(f.options["mode"])
        hit = [x.size for x in a.files if not x.fixed and skip(x.path)]
        self.skip_row.set_subtitle(ngettext("{0} file, {1}", "{0} files, {1}", len(hit)).format(len(hit), size(sum(hit))))

    # --- working
    def _working(self):
        f = self.folder
        self.progress = Gtk.ProgressBar(css_classes=["size-bar"], fraction=f.job.fraction if f.job else 0)
        self.numbers = label("", "big-number")
        self.left = label("", "dim-label")
        self.file = label("", "caption", "dim-label")
        self.file.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        what = _("Uncompressing") if f.target is None else _("Compressing with {0}").format(mode_name(f.target))
        if f.state == model.WAITING:
            what = _("Waiting for the folders before it")
        self.what = label(what, "heading")
        self.body.append(box(self.what, self.numbers, self.progress, self.left, self.file, spacing=8))
        self.body.append(label(_("You can keep using the computer, and even the files in this folder."), "dim-label", wrap=True))
        self.actions.pack_end(button(_("Cancel"), lambda: self.controller.cancel(f)))
        if f.state == model.WORKING and f.job:
            if f.job.paused:
                self.actions.pack_end(button(_("Resume"), lambda: self._pause(f.job.resume), "suggested-action"))
            else:
                self.actions.pack_end(button(_("Pause"), lambda: self._pause(f.job.pause)))
        self._progress()
        self.timer = GLib.timeout_add(250, self._progress)

    def _pause(self, action):
        action()
        self.folder.update()

    def _progress(self):
        f = self.folder
        if f.job:
            self.progress.set_fraction(f.job.fraction)
            self.numbers.set_label(percent(f.job.fraction))
            left = f.job.eta()
            self.left.set_label(_("Paused") if f.job.paused else
                                _("Finishing…") if f.job.fraction >= 1 else
                                duration(left) if left is not None else _("Estimating time…"))
            if f.job.sharing:
                self.what.set_label(_("Looking for identical files"))
            self.file.set_label(f.job.current.removeprefix(f.path + "/").encode("utf-8", "replace").decode())
        self.page.rows[f].refresh()
        return True


class SkipDialog(Adw.Dialog):
    """Which file types of one folder are skipped, plus free-form patterns."""

    def __init__(self, detail):
        super().__init__(title=_("Skipped files"), content_width=480, content_height=600)
        self.detail, self.folder = detail, detail.folder
        page = Adw.PreferencesPage()
        self.patterns = Adw.PreferencesGroup(
            title=_("Own patterns"), description=_("A file type (.pak), a file or folder name, or a path such as movies/*.bin"))
        entry = Adw.EntryRow(title=_("Add a pattern"), show_apply_button=True)
        entry.connect("apply", self._add)
        self.patterns.add(entry)
        page.add(self.patterns)
        self.pattern_rows = []
        types = Adw.PreferencesGroup(title=_("File types in this folder"), description=_("Checked types are skipped."))
        skipped = set(self.folder.skip_patterns())
        for ext, count, total, ratio in self.folder.analysis.extensions()[:200]:
            if not ext:
                continue
            text = ngettext("{0} file, {1}", "{0} files, {1}", count).format(count, size(total))
            if ratio is not None:
                text += " · " + _("shrinks by {0}").format(percent(1 - ratio))
            row = Adw.ActionRow(title=GLib.markup_escape_text(ext.encode("utf-8", "replace").decode()), subtitle=text)
            check = Gtk.CheckButton(active=ext in skipped, valign=Gtk.Align.CENTER)
            check.connect("toggled", self._toggled, ext)
            row.add_prefix(check)
            row.set_activatable_widget(check)
            types.add(row)
        page.add(types)
        view = Adw.ToolbarView(content=page)
        view.add_top_bar(Adw.HeaderBar())
        self.set_child(view)
        self._list_patterns()
        self.connect("closed", lambda *_a: detail._refresh_estimates())

    def _list_patterns(self):
        for row in self.pattern_rows:
            self.patterns.remove(row)
        known = {e for e, *_r in self.folder.analysis.extensions()}
        self.pattern_rows = []
        for pattern in self.folder.extra:
            if pattern in known:
                continue
            row = Adw.ActionRow(title=GLib.markup_escape_text(pattern))
            row.add_suffix(button(_("Remove"), lambda p=pattern: self._remove(p), "flat", icon="user-trash-symbolic"))
            self.patterns.add(row)
            self.pattern_rows.append(row)

    def _add(self, entry):
        pattern = entry.get_text().strip()
        if pattern and pattern not in self.folder.extra:
            self.folder.extra.append(pattern)
            self.folder.remember()
            self._list_patterns()
        entry.set_text("")

    def _remove(self, pattern):
        self.folder.extra.remove(pattern)
        self.folder.remember()
        self._list_patterns()

    def _toggled(self, check, ext):
        f = self.folder
        for items in (f.extra, f.keep):
            if ext in items:
                items.remove(ext)
        if check.get_active() != (ext in f.skip_patterns()):
            (f.extra if check.get_active() else f.keep).append(ext)
        f.remember()
