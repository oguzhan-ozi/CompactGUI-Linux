"""Files in the user's home that start the program at login or from file managers."""
import os
import shlex
import shutil
import sys

from . import APP_ID, APP_NAME

CONFIG = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
DATA = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")


def command():
    return os.environ.get("APPIMAGE") or shutil.which("compactgui-linux") or os.path.abspath(sys.argv[0])


def _exec(*args):
    """Quote for the Exec key of desktop files."""
    quoted = "".join("\\" + c if c in '"`$\\' else c for c in command()).replace("\\", "\\\\").replace("%", "%%")
    return " ".join([f'"{quoted}"', *args])


def _apply(files, enabled):
    for path, content, mode in files:
        if enabled:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            os.chmod(path, mode)
        elif os.path.exists(path):
            os.remove(path)


def set_autostart(enabled):
    _apply([(f"{CONFIG}/autostart/{APP_ID}.desktop",
             f"[Desktop Entry]\nType=Application\nName={APP_NAME}\nIcon={APP_ID}\n"
             f"Exec={_exec('--background')}\n", 0o644)], enabled)


def set_file_manager(enabled, text):
    """GNOME Files, Caja, Nemo and Dolphin. `text` is the translated menu entry."""
    script = f'#!/bin/sh\nexec {shlex.quote(command())} "$@"\n'
    _apply([
        (f"{DATA}/nautilus/scripts/{APP_NAME}", script, 0o755),
        (f"{CONFIG}/caja/scripts/{APP_NAME}", script, 0o755),
        (f"{DATA}/nemo/actions/{APP_ID}.nemo_action",
         f"[Nemo Action]\nName={text}\nIcon-Name={APP_ID}\nExec={_exec('%F')}\nSelection=notnone\nExtensions=dir;\nQuote=double\n",
         0o644),
        (f"{DATA}/kio/servicemenus/{APP_ID}.desktop",
         f"[Desktop Entry]\nType=Service\nMimeType=inode/directory;\nActions=compress;\n\n"
         f"[Desktop Action compress]\nName={text}\nIcon={APP_ID}\nExec={_exec('%F')}\n", 0o755),
    ], enabled)
