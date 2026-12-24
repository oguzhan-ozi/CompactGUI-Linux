"""Find installed Steam games of native, Flatpak and Snap Steam."""
import glob
import os
import re
from dataclasses import dataclass

_PAIR = re.compile(r'"([^"]+)"\s+"((?:\\.|[^"\\])*)"')
_ROOTS = ("~/.local/share/Steam", "~/.steam/steam", "~/.steam/debian-installation",
          "~/.var/app/com.valvesoftware.Steam/.local/share/Steam",
          "~/.var/app/com.valvesoftware.Steam/data/Steam",
          "~/snap/steam/common/.local/share/Steam")


@dataclass(frozen=True)
class Game:
    appid: int
    name: str
    path: str
    cover: str
    busy: bool  # Steam is downloading or updating it


def _pairs(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return [(k.lower(), re.sub(r"\\(.)", r"\1", v)) for k, v in _PAIR.findall(f.read())]
    except OSError:
        return []


def _cover(roots, appid):
    for root in roots:
        cache = f"{root}/appcache/librarycache"
        for pattern in (f"{appid}/header.jpg", f"{appid}/*/header.jpg", f"{appid}_header.jpg",
                        f"{appid}/library_header.jpg", f"{appid}/*/library_header.jpg"):
            if found := glob.glob(f"{cache}/{pattern}"):
                return found[0]
    return ""


def games(roots=_ROOTS):
    roots = list(dict.fromkeys(os.path.realpath(os.path.expanduser(r)) for r in roots))
    roots = [r for r in roots if os.path.isdir(r + "/steamapps")]
    libraries = list(roots)
    for root in roots:
        libraries += [os.path.realpath(v) for k, v in _pairs(root + "/steamapps/libraryfolders.vdf") if k == "path"]
    found = {}
    for library in dict.fromkeys(libraries):
        for manifest in glob.glob(glob.escape(library) + "/steamapps/appmanifest_*.acf"):
            info = {}
            for key, value in _pairs(manifest):
                info.setdefault(key, value)  # the top level comes first
            path = f"{library}/steamapps/common/{info.get('installdir', '')}"
            if info.get("appid", "").isdigit() and info.get("installdir") and os.path.isdir(path):
                appid = int(info["appid"])
                found[path] = Game(appid, info.get("name") or info["installdir"], path, _cover(roots, appid),
                                   info.get("stateflags", "4") != "4")
    return sorted(found.values(), key=lambda g: g.name.casefold())
