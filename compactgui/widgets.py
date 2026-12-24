"""Small helpers shared by the pages."""
import os

from gi.repository import GLib, Gtk, Pango

from .engine import MODE_NAMES
from .i18n import _, ngettext

MODE_HINTS = {
    "lzo": lambda: _("Fastest, smallest savings"),
    "zstd:3": lambda: _("Fast, good savings"),
    "zstd:9": lambda: _("Balanced, better savings"),
    "zstd:15": lambda: _("Slowest, best savings"),
    "mai": lambda: "Made with ai",  # the author's wording, the same in every language
}
ERRORS = {
    "missing": lambda: _("This folder does not exist."),
    "system": lambda: _("System folders cannot be compressed here."),
    "not_btrfs": lambda: _("This folder is not on a Btrfs drive. Transparent compression needs Btrfs; "
                           "ext4 and NTFS do not offer it."),
    "read_only": lambda: _("You do not have permission to change this folder."),
    "empty": lambda: _("This folder contains no files."),
}


def size(n):
    return GLib.format_size(max(0, int(n)))


def home_path(path):
    home = os.path.realpath(os.path.expanduser("~"))
    return "~" + path[len(home):] if path.startswith(home + "/") else path


def percent(x):
    return _("{0}%").format(round(100 * x))


def mode_name(mode):
    return MODE_NAMES.get(mode, mode)


def duration(seconds):
    if seconds < 60:
        return _("less than a minute left")
    minutes = round(seconds / 60)
    if minutes < 60:
        return ngettext("about {0} minute left", "about {0} minutes left", minutes).format(minutes)
    hours = round(minutes / 60)
    return ngettext("about {0} hour left", "about {0} hours left", hours).format(hours)


def when(stamp):
    return GLib.DateTime.new_from_unix_local(int(stamp)).format("%x %H:%M")


def label(text="", *css, wrap=False, xalign=0.0, **props):
    w = Gtk.Label(label=text, xalign=xalign, wrap=wrap, css_classes=list(css), **props)
    if wrap:
        w.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
    else:
        w.set_ellipsize(Pango.EllipsizeMode.END)
    return w


def box(*children, vertical=True, spacing=6, **props):
    w = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,
                spacing=spacing, **props)
    for child in children:
        w.append(child)
    return w


def button(text, handler, *css, icon=None, tooltip=None, **props):
    w = Gtk.Button(css_classes=list(css), valign=Gtk.Align.CENTER, **props)
    if icon:
        w.set_icon_name(icon)
        w.set_tooltip_text(tooltip or text)
        w.update_property([Gtk.AccessibleProperty.LABEL], [tooltip or text])
    else:
        w.set_label(text)
        w.set_tooltip_text(tooltip)
    w.connect("clicked", lambda *_a: handler())
    return w


def clear(container):
    while child := container.get_first_child():
        container.remove(child)


def choose_folder(parent, then):
    dialog = Gtk.FileDialog(title=_("Choose a folder"), modal=True)

    def done(d, result):
        try:
            paths = [f.get_path() for f in d.select_multiple_folders_finish(result)]
        except GLib.Error:
            return
        for path in filter(None, paths):
            then(path)
    dialog.select_multiple_folders(parent, None, done)
