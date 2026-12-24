"""Folders, the work queue and the background watcher. Emits signals on the GTK main thread."""
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from gi.repository import Gio, GLib, GObject

from . import btrfs, engine
from .engine import Cancelled, FolderError, SkipMatcher
from .store import FOLDER_OPTIONS

ANALYSING, READY, WAITING, WORKING, ERROR = "analysing", "ready", "waiting", "working", "error"


class Folder(GObject.Object):
    __gsignals__ = {"changed": (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self, store, path, name="", appid=0, cover=""):
        super().__init__()
        record = store.folders.get(path, {})
        self.store, self.path = store, path
        self.name = name or record.get("name") or os.path.basename(path) or path
        self.appid = appid or record.get("appid", 0)
        self.cover = cover
        self.options = {k: store[k] for k in FOLDER_OPTIONS} | {
            k: v for k, v in record.get("options", {}).items() if k in FOLDER_OPTIONS}
        self.extra = list(record.get("extra", []))  # patterns skipped only here
        self.keep = list(record.get("keep", []))    # patterns the lists would skip, but not here
        self.state = ANALYSING
        self.error = ""
        self.analysis = None
        self.target = None       # mode the queued job will apply; None = uncompress
        self.job = None
        self.report = None       # of the last job
        self.before = 0          # bytes on disk before the last job
        self.quiet = False       # started by the watcher

    def update(self, state=None):
        if state:
            self.state = state
        self.emit("changed")

    def skip_patterns(self, mode=None):
        patterns = set(self.extra)
        if mode == "mai":  # looks at the content itself, only the user's own patterns count
            return sorted(patterns)
        if self.options["skip_known"]:
            patterns.update(self.store["global_skip"])
        if self.options["skip_smart"] and self.analysis:
            patterns.update(self.analysis.poor_extensions())
        return sorted(patterns - set(self.keep))

    def skip(self, mode=None):
        return SkipMatcher(self.path, self.skip_patterns(mode))

    def estimate(self, mode):
        return self.analysis.disk(mode, self.skip(mode), self.options["skip_shared"], self.options["dedupe"])

    def remember(self):
        """Persist options once the folder has a record (that is, after its first job)."""
        if self.path in self.store.folders:
            self.store.folders[self.path] |= {"options": dict(self.options), "extra": self.extra, "keep": self.keep}
            self.store.save()


class Controller(GObject.Object):
    __gsignals__ = {
        "folders-changed": (GObject.SignalFlags.RUN_FIRST, None, ()),
        "records-changed": (GObject.SignalFlags.RUN_FIRST, None, ()),
        "busy-changed": (GObject.SignalFlags.RUN_FIRST, None, ()),
        "finished": (GObject.SignalFlags.RUN_FIRST, None, (object,)),
    }

    def __init__(self, store):
        super().__init__()
        self.store = store
        self.folders = []        # shown on the Folders page
        self.queue = []          # waiting for the worker, in order
        self.active = None
        self.checked = {}        # watched path -> (changed files, changed bytes, newest)
        self._closing = threading.Event()
        self._scans = ThreadPoolExecutor(1)
        self._work = ThreadPoolExecutor(1)
        self._checks = ThreadPoolExecutor(1)
        self._checking = False
        GLib.timeout_add_seconds(60, self._tick)

    # --- folders
    def find(self, path):
        return next((f for f in self.folders if f.path == path), None)

    def add(self, path, analysis=None, **info):
        path = os.path.realpath(path)
        folder = self.find(path)
        if not folder:
            folder = Folder(self.store, path, **info)
            self.folders.append(folder)
            if analysis:  # already measured on the Steam page
                folder.analysis, folder.state = analysis, READY
                self._fit_mode(folder)
            else:
                self.analyse(folder)
            self.emit("folders-changed")
        return folder

    def remove(self, folder):
        if folder.state != WORKING:
            if folder in self.queue:
                self.queue.remove(folder)
            self.folders.remove(folder)
            self.emit("folders-changed")

    def move(self, folder, step):
        i = self.folders.index(folder)
        j = max(0, min(len(self.folders) - 1, i + step))
        self.folders.insert(j, self.folders.pop(i))
        self.queue.sort(key=lambda f: self.folders.index(f) if f in self.folders else len(self.folders))
        self.emit("folders-changed")

    def analyse(self, folder, samples=None):
        folder.update(ANALYSING)
        self._scans.submit(self._analyse, folder, samples)

    def _scan(self, folder, samples=None, job=None):
        extra = {"samples": samples} if samples else {}
        return engine.analyse(folder.path, self.store.history(folder.path, job), cancel=self._closing, **extra)

    def _analyse(self, folder, samples):
        try:
            folder.analysis, folder.error, state = self._scan(folder, samples), "", READY
        except Cancelled:
            return
        except FolderError as e:
            folder.error, state = e.code, ERROR
        except OSError as e:
            folder.error, state = e.strerror or str(e), ERROR
        GLib.idle_add(self._analysed, folder, state)

    def _analysed(self, folder, state):
        if folder.state == ANALYSING:
            if state == READY:
                self._fit_mode(folder)
            folder.update(state)

    @staticmethod
    def _fit_mode(folder):
        modes = folder.analysis.usable_modes()
        if folder.options["mode"] not in modes:  # an older kernel
            folder.options["mode"] = modes[-1]

    # --- jobs
    def start(self, folder, mode, quiet=False):
        """Queue `folder`; mode None uncompresses."""
        if folder in self.queue or folder is self.active or folder.state != READY:
            return
        if not quiet and self.active and self.active.quiet and self.active.job:
            self.active.job.cancel()  # the user goes first; the watcher picks its folder up again later
        folder.target, folder.quiet = mode, quiet
        self.queue.append(folder)
        folder.update(WAITING)
        self._next()

    def cancel(self, folder):
        if folder in self.queue:
            self.queue.remove(folder)
            folder.update(READY)
        elif folder.job:
            folder.job.cancel()
            folder.update()

    def _next(self):
        if self.active or not self.queue or self._closing.is_set():
            return
        folder = self.active = self.queue.pop(0)
        folder.report = None
        folder.before = folder.analysis.disk()
        # Everything that reads shared state happens here, on the main thread.
        folder.job = engine.Job(
            folder.analysis, folder.target, folder.skip(folder.target), folder.options["skip_shared"],
            self.store.history(folder.path), 1 if folder.quiet else self.store["threads"], folder.options["keep_new"],
            folder.options["dedupe"])
        record = {"name": folder.name, "appid": folder.appid, "options": dict(folder.options),
                  "extra": folder.extra, "keep": folder.keep, "mode": folder.target,
                  "skip": folder.skip_patterns(folder.target), "skip_shared": folder.options["skip_shared"]}
        folder.update(WORKING)
        self.emit("busy-changed")
        self._work.submit(self._run, folder, record)

    def _run(self, folder, record):
        report, stamp = engine.Report(), 0
        try:
            if not folder.job.files or self.store["ignore_space"] or folder.job.has_space():
                report = folder.job.run()
                stamp = time.time()
            else:
                report.no_space = True
            done = record["mode"] and stamp and not report.cancelled and not report.no_space
            folder.analysis = self._scan(folder, job=record | {"stamp": stamp} if done else None)
        except Cancelled:
            return
        except (OSError, FolderError) as e:
            report.failures.append((folder.path, getattr(e, "strerror", None) or str(e)))
        if stamp and not report.cancelled and not report.no_space:
            record["stamp"] = stamp
        GLib.idle_add(self._done, folder, report, record)

    def _done(self, folder, report, record):
        folder.job, folder.report, self.active = None, report, None
        if "stamp" in record:
            if record["mode"]:
                self.store.folders[folder.path] = record | {
                    "before": folder.analysis.total, "after": folder.analysis.disk()}
                self.checked[folder.path] = (0, 0, 0)
            else:
                self.store.folders.pop(folder.path, None)
            self.store.save()
        folder.update(READY)
        self.emit("records-changed")
        self.emit("busy-changed")
        self.emit("finished", folder)
        self._next()

    @property
    def busy(self):
        return bool(self.active or self.queue)

    def shutdown(self):
        self._closing.set()
        self.queue.clear()
        if self.active and self.active.job:
            self.active.job.cancel()
        for pool in (self._scans, self._work, self._checks):
            pool.shutdown(wait=True, cancel_futures=True)

    # --- watching
    def unwatch(self, path):
        self.store.folders[path]["options"]["watch"] = False
        self.store.save()
        if folder := self.find(path):
            folder.options["watch"] = False
            folder.update()
        self.emit("records-changed")

    def check(self, then=None):
        """Count what changed in the watched folders since they were compressed."""
        if self._checking:
            return
        self._checking = True
        jobs = [(p, r["stamp"], r.get("skip", [])) for p, r in self.store.watched().items()]

        def work():
            found = {p: engine.changed_since(p, stamp, SkipMatcher(p, skip))
                     for p, stamp, skip in jobs if os.path.isdir(p) and not self._closing.is_set()}
            GLib.idle_add(finish, found)

        def finish(found):
            self._checking = False
            self.checked = found
            self.emit("records-changed")
            if then:
                then()

        self._checks.submit(work)

    def recompress_changed(self, everything=False):
        """Queue watched folders with new data. The automatic run leaves games in use and fresh updates alone."""
        for path, record in self.store.watched().items():
            changed, _, newest = self.checked.get(path, (0, 0, 0))
            if not changed or (not everything and (time.time() - newest < 300 or engine.in_use(path))):
                continue
            folder = self.find(path) or Folder(self.store, path)
            if folder in self.queue or folder is self.active or folder.state == ANALYSING and folder.analysis:
                continue
            handler = folder.connect("changed", self._start_when_ready, record["mode"], not everything)
            folder.handler = handler
            self.analyse(folder)

    def _start_when_ready(self, folder, mode, quiet):
        if folder.state in (READY, ERROR):
            folder.disconnect(folder.handler)
            self.start(folder, mode, quiet)

    def _tick(self):
        mode = self.store["background"]
        if mode == "never" or not self.store.watched():
            return True
        idle = is_idle() if "idle" in mode or (self.active and self.active.quiet) else True
        if self.active and self.active.quiet and self.active.job and "idle" in mode:
            if self.active.job.paused == idle:
                (self.active.job.resume if idle else self.active.job.pause)()
                self.active.update()
        now = time.time()
        if self.busy or ("idle" in mode and not idle):
            return True
        if mode == "idle":
            due = now - getattr(self, "_last_check", 0) > 900
        else:
            due = now >= next_run(self.store["last_scheduled"], self.store["every_days"], self.store["at_minute"])
        if due:
            self._last_check = now
            if mode != "idle":
                self.store["last_scheduled"] = int(now)
            self.check(then=self.recompress_changed)
        return True


def next_run(last, every_days, at_minute):
    """Unix time of the scheduled run following `last`."""
    def on(day):
        return time.mktime((base.tm_year, base.tm_mon, day, at_minute // 60, at_minute % 60, 0, 0, 0, -1))
    base = time.localtime(last)
    due = on(base.tm_mday)
    return due if due > last else on(base.tm_mday + every_days)


def is_idle(threshold=300):
    """True if the user has been away for a while, asking whichever service this desktop offers."""
    def call(bus, name, path, interface, method, reply):
        return bus.call_sync(name, path, interface, method, None, GLib.VariantType(reply),
                             Gio.DBusCallFlags.NO_AUTO_START, 1000, None).unpack()[0]
    try:
        session = Gio.bus_get_sync(Gio.BusType.SESSION)
        return call(session, "org.gnome.Mutter.IdleMonitor", "/org/gnome/Mutter/IdleMonitor/Core",
                    "org.gnome.Mutter.IdleMonitor", "GetIdletime", "(t)") > threshold * 1000
    except GLib.Error:
        pass
    try:
        return call(session, "org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver",
                    "org.freedesktop.ScreenSaver", "GetActive", "(b)")
    except (GLib.Error, UnboundLocalError):
        pass
    try:
        system = Gio.bus_get_sync(Gio.BusType.SYSTEM)
        return system.call_sync(
            "org.freedesktop.login1", "/org/freedesktop/login1/session/auto", "org.freedesktop.DBus.Properties", "Get",
            GLib.Variant("(ss)", ("org.freedesktop.login1.Session", "IdleHint")), GLib.VariantType("(v)"),
            Gio.DBusCallFlags.NONE, 1000, None).unpack()[0]
    except GLib.Error:
        return False
