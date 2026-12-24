"""Settings, per-folder records and the community database cache."""
import json
import os
import time
import urllib.request

from . import REPO, VERSION, engine

DATA_DIR = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "compactgui-linux")
DATABASE_URL = "https://raw.githubusercontent.com/IridiumIO/CompactGUI/database/database.json"

DEFAULTS = {
    "language": "",
    "mode": engine.DEFAULT_MODE,
    "skip_known": True,
    "skip_smart": True,
    "skip_shared": True,
    "dedupe": True,
    "keep_new": True,
    "watch": False,
    "global_skip": list(engine.GLOBAL_SKIP),
    "threads": 0,
    "ignore_space": False,
    "background": "idle",       # never | idle | schedule | schedule_idle
    "every_days": 1,
    "at_minute": 3 * 60,        # of the day
    "last_scheduled": 0,
    "autostart": False,
    "notify": True,
    "check_updates": True,
    "hide_steam": False,
    "hide_database": False,
    "file_manager": False,
    "window": [1080, 760],
}
FOLDER_OPTIONS = ("mode", "skip_known", "skip_smart", "skip_shared", "dedupe", "keep_new", "watch")


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temp = f"{path}.{os.getpid()}.tmp"
    with open(temp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp, path)


class Store:
    def __init__(self, directory=DATA_DIR):
        self.path = os.path.join(directory, "state.json")
        self.settings = dict(DEFAULTS)
        # path -> {name, appid, options, extra, keep, mode, stamp, skip, before, after}
        self.folders = {}
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
            for key, value in data["settings"].items():
                if key in DEFAULTS and isinstance(value, type(DEFAULTS[key])):
                    self.settings[key] = value
            self.folders = {p: r for p, r in data["folders"].items() if isinstance(r, dict)}
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, AttributeError):
            try:
                os.replace(self.path, self.path + ".broken")  # keep it for the user, start fresh
            except OSError:
                pass

    def save(self):
        _write(self.path, json.dumps({"settings": self.settings, "folders": self.folders},
                                     ensure_ascii=False, indent=1).encode())

    def __getitem__(self, key):
        return self.settings[key]

    def __setitem__(self, key, value):
        self.settings[key] = value
        self.save()

    def history(self, folder, job=None):
        """history() callback for the engine: what we last did to a file that has not changed since.

        `job` is the record of a job that just ended and is not stored yet.
        """
        path = folder
        if job:
            return self._history(folder, job)
        while (record := self.folders.get(path)) is None or not record.get("mode"):
            if path == "/":
                return lambda f: None
            path = os.path.dirname(path)
        return self._history(path, record)

    @staticmethod
    def _history(path, record):
        skipped = engine.SkipMatcher(path, record.get("skip", []))
        mode, stamp, shared = record["mode"], record["stamp"], record.get("skip_shared", True)
        return lambda f: mode if f.ctime <= stamp and not skipped(f.path) and not (shared and f.shared) else None

    def watched(self):
        return {p: r for p, r in self.folders.items() if r.get("options", {}).get("watch") and r.get("mode")}


def _get(url):
    request = urllib.request.Request(url, headers={"User-Agent": "CompactGUI-Linux"})
    return urllib.request.urlopen(request, timeout=20)


def load_database(directory=DATA_DIR, refresh=True):
    """Community results as a list of dicts; downloads at most every 6 hours. May raise OSError/ValueError."""
    path = os.path.join(directory, "database.json")
    fresh = os.path.exists(path) and time.time() - os.path.getmtime(path) < 6 * 3600
    error = None
    if refresh and not fresh:
        try:
            with _get(DATABASE_URL) as response:
                raw = response.read(100 << 20)
            if isinstance(json.loads(raw), list):
                _write(path, raw)
        except (OSError, ValueError) as e:
            error = e
    if error and not os.path.exists(path):
        raise error
    rows = []
    with open(path, encoding="utf-8") as f:
        for g in json.load(f):
            try:
                saved = {r["CompType"]: 1 - r["AfterBytes"] / r["BeforeBytes"]
                         for r in g["CompressionResults"] if r["BeforeBytes"] > 0}
                rows.append((str(g["GameName"]), int(g["SteamID"]), [saved.get(i) for i in range(4)],
                             sum(r["TotalResults"] for r in g["CompressionResults"])))
            except (KeyError, TypeError, ValueError):
                continue
    return rows


def newer_version():
    """Tag of a newer release, or None. Network errors count as none."""
    def key(v):
        return tuple(int(x) for x in v.lstrip("v").split("."))
    try:
        with _get(f"https://api.github.com/repos/{REPO}/releases/latest") as response:
            tag = json.load(response)["tag_name"]
        return tag if key(tag) > key(VERSION) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None
