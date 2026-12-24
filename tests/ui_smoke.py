"""Drives the real window end to end on btrfs. CGUI_SHOTS=dir also saves screenshots, CGUI_LANG picks the language.

Needs a display; `GDK_BACKEND=broadway` with a running gtk4-broadwayd is enough.
"""
import os
import random
import shutil
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
base = tempfile.mkdtemp(prefix=".cgui-ui-", dir=os.environ.get("CGUI_TEST_DIR", ROOT))
# In the AppImage, XDG_CONFIG_HOME is already a stand-in and CGUI_CONFIG_HOME the real one.
os.environ["CGUI_CONFIG_HOME" if "CGUI_CONFIG_HOME" in os.environ else "XDG_CONFIG_HOME"] = base + "/config"
if theme := os.environ.get("CGUI_USER_THEME"):  # a ~/.config/gtk-4.0 folder with the user's own CSS
    os.makedirs(base + "/config")
    os.symlink(theme, base + "/config/gtk-4.0")
os.environ.update(XDG_DATA_HOME=base + "/data", HOME=base + "/home", GTK_A11Y="none",
                  GSETTINGS_BACKEND="memory", GSK_RENDERER="cairo")
SHOTS = os.environ.get("CGUI_SHOTS")

from compactgui import i18n, store  # noqa: E402

i18n.setup(os.environ.get("CGUI_LANG", "en"))
store.DEFAULTS["check_updates"] = False
from compactgui import app as appmod, engine, model  # noqa: E402
from gi.repository import Adw, GLib, Graphene, Gtk  # noqa: E402

NAMES = {101: "SuperTuxKart", 102: "0 A.D.", 103: "Xonotic", 104: "Battle for Wesnoth"}


def fake_steam():
    steam = base + "/home/.local/share/Steam/steamapps"
    r = random.Random(4)
    words = [bytes(r.choices(b"abcdefghijklmnopqrstuvwxyz0123", k=r.randint(2, 9))) for _ in range(900)]
    for i, (appid, name) in enumerate(NAMES.items()):
        folder = f"{steam}/common/{name}"
        os.makedirs(folder + "/data")
        for n in range(6):
            with open(f"{folder}/data/level{n}.pak", "wb") as f:
                blob = b" ".join(r.choices(words, k=150_000))
                f.write(blob * 6 + r.randbytes(len(blob) * (2 + 3 * i)))
        with open(folder + "/data/intro.webm", "wb") as f:
            f.write(r.randbytes(9_000_000))
        with open(f"{steam}/appmanifest_{appid}.acf", "w") as f:
            f.write(f'"AppState"\n{{\n\t"appid"\t\t"{appid}"\n\t"name"\t\t"{name}"\n\t"StateFlags"\t\t"4"\n\t"installdir"\t\t"{name}"\n}}\n')
    with open(steam + "/libraryfolders.vdf", "w") as f:
        f.write(f'"libraryfolders"\n{{\n\t"0"\n\t{{\n\t\t"path"\t\t"{os.path.dirname(steam)}"\n\t}}\n}}\n')
    # The disk may be mounted with compression already; start from plain files.
    assert not engine.Job(engine.analyse(steam + "/common", samples=1), None).run().failures
    return steam + "/common/"


def wait(check, seconds=60):
    end = time.time() + seconds
    while not check():
        assert time.time() < end, "timed out"
        GLib.MainContext.default().iteration(False)
        time.sleep(0.002)


def settle(seconds=0.6):
    end = time.time() + seconds
    wait(lambda: time.time() > end)


def shot(window, name):
    settle()
    if not SHOTS:
        return
    w, h = window.get_width(), window.get_height()
    snapshot = Gtk.Snapshot()
    _found, background = window.get_style_context().lookup_color("window_bg_color")
    snapshot.append_color(background, Graphene.Rect().init(0, 0, w, h))
    Adw.ApplicationWindow.do_snapshot(window, snapshot)
    texture = window.get_renderer().render_texture(snapshot.to_node(), Graphene.Rect().init(0, 0, w, h))
    texture.save_to_png(f"{SHOTS}/{name}.png")


def readable(window):
    """Text must stand out from the window behind it, whatever theme the user has."""
    def light(c):
        return 0.3 * c.red + 0.59 * c.green + 0.11 * c.blue
    style = window.get_style_context()
    text, back = style.get_color(), style.lookup_color("window_bg_color")[1]
    assert abs(light(text) - light(back)) > 0.5, (text.to_string(), back.to_string())


def find(widget, kind, text):
    child = widget.get_first_child()
    while child:
        if isinstance(child, kind) and text in (getattr(child, "get_label", lambda: "")() or "",
                                                getattr(child, "get_title", lambda: "")()):
            return child
        if hit := find(child, kind, text):
            return hit
        child = child.get_next_sibling()
    return None


def main():
    _ = i18n._
    common = fake_steam()
    app = appmod.App()
    app.register(None)
    Gtk.Settings.get_default().props.gtk_enable_animations = False
    app.activate()
    win, c = app.window, app.controller
    settle()
    shot(win, "empty")
    readable(win)

    win.folders.open("/usr")
    folder = c.folders[0]
    wait(lambda: folder.state == model.ERROR)
    shot(win, "error")
    c.remove(folder)

    with open(common + "0 A.D./data/level0.pak", "rb") as f, open(common + "0 A.D./copy.pak", "wb") as g:
        g.write(f.read())
    win.show_page("steam")
    settle()
    wait(lambda: all(r.ready for r in win.steam.rows))
    assert len(win.steam.rows) == 4 and win.steam.rows[0].mode, [r.game for r in win.steam.rows]
    shot(win, "steam")

    win.folders.open(common + "0 A.D.")
    folder = c.folders[0]
    folder.name = "0 A.D."
    c.add(common + "Xonotic")
    c.add(common + "SuperTuxKart")
    wait(lambda: all(f.state == model.READY for f in c.folders))
    folder.options["watch"] = True
    folder.update()
    win.folders.show(folder)
    shot(win, "folder")
    before = folder.analysis.disk()
    folder.options["mode"] = "mai"
    folder.update()
    shot(win, "mai")
    assert not any(row.get_sensitive() for row in win.folders.detail.get_child().list_rows)
    folder.options["mode"] = "zstd:9"
    folder.update()
    find(win.folders.detail, Gtk.Button, _("Compress")).emit("clicked")
    assert folder.state in (model.WORKING, model.WAITING)
    folder.job.pause()
    folder.update()
    shot(win, "working")
    folder.job.resume()
    wait(lambda: folder.report)
    assert not folder.report.failures and folder.analysis.disk() < before, (folder.report, before, folder.analysis.disk())
    promised = folder.estimate("zstd:9")
    assert abs(folder.analysis.disk() - promised) < 0.03 * folder.analysis.total, (folder.analysis.disk(), promised)
    assert folder.analysis.internal > 0  # the copy shares its storage now
    shot(win, "result")

    from compactgui.folders_page import SkipDialog
    dialog = SkipDialog(win.folders.detail.get_child())
    dialog.present(win)
    dialog._add(type("E", (), {"get_text": lambda s: "movies/*.bin", "set_text": lambda s, t: None})())
    assert "movies/*.bin" in folder.skip_patterns()
    shot(win, "skip")
    dialog._remove("movies/*.bin")
    dialog.force_close()
    settle()

    # A watched folder that changes is found and compressed again.
    assert list(c.store.watched()) == [folder.path]
    with open(folder.path + "/data/update.pak", "wb") as f:
        f.write(b"new content of an update " * 400_000)
    win.show_page("watched")
    wait(lambda: c.checked.get(folder.path, (0,))[0] == 1)
    shot(win, "watched")
    folder.report = None
    c.recompress_changed(everything=True)
    wait(lambda: folder.report)
    c.check()
    wait(lambda: not c._checking)
    settle()
    assert c.checked[folder.path][0] == 0, c.checked

    # Uncompress forgets the folder.
    find(win.folders.detail, Gtk.Button, _("Uncompress")).emit("clicked")
    folder.report = None
    wait(lambda: folder.report)
    assert not c.store.folders and not any(f.encoded for f in folder.analysis.files if not f.fixed)

    # One click in the Steam library queues and compresses the game.
    row = next(r for r in win.steam.rows if r.game.appid == 104)
    row.action.emit("clicked")
    game = c.find(row.game.path)
    wait(lambda: game.report)
    assert not game.report.failures and row.saved > 0

    if SHOTS:
        database = os.environ.get("CGUI_DB")
        if database:
            shutil.copy(database, base + "/data/compactgui-linux/database.json")
        win.show_page("database")
        settle(3)
        shot(win, "database")
        win.show_page("folders")
    for name in ("general", "compression", "background"):
        dialog = appmod.Preferences(win)
        dialog.set_visible_page_name(name)
        dialog.present(win)
        shot(win, "preferences-" + name)
        dialog.force_close()
        settle()
    app._about()
    shot(win, "about")
    appmod.integration.set_file_manager(True, "x")
    appmod.integration.set_autostart(True)
    assert os.path.exists(f"{base}/config/autostart/{appmod.APP_ID}.desktop")
    appmod.integration.set_file_manager(False, "x")
    win.set_default_size(400, 700)
    app._quit()
    assert engine.verify(folder.path)
    print("ui ok")


try:
    main()
finally:
    shutil.rmtree(base)
