"""Linux desktop helpers: read the selected text and register the hotkey.

Linux keeps the current selection in its own buffer (the "primary selection"), so nothing has
to be copied and the clipboard is never touched. Wayland does not let programs listen for keys,
so the hotkey is a GNOME custom shortcut that runs `read_aloud --read-selection`.
"""

from __future__ import annotations

import ast
import logging
import os
import shlex
import shutil
import subprocess
import sys
import threading
from typing import Callable

from PySide6.QtGui import QClipboard, QGuiApplication

log = logging.getLogger("read_aloud")
GRAB_ON_UI_THREAD = True
TRACKS_MOUSE = False

MEDIA_KEYS = "org.gnome.settings-daemon.plugins.media-keys"
SHORTCUT_PATH = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/read-aloud/"
SHORTCUT_SCHEMA = f"{MEDIA_KEYS}.custom-keybinding:{SHORTCUT_PATH}"
_MODS = {"ctrl": "<Control>", "control": "<Control>", "alt": "<Alt>", "shift": "<Shift>", "win": "<Super>"}


def is_wayland() -> bool:
    return bool(os.environ.get("WAYLAND_DISPLAY")) or os.environ.get("XDG_SESSION_TYPE") == "wayland"


# --- selection and clipboard (call these from the UI thread) ------------------
def read_clipboard_text() -> str:
    return QGuiApplication.clipboard().text(QClipboard.Mode.Clipboard)


def grab_selected_text() -> str:
    return QGuiApplication.clipboard().text(QClipboard.Mode.Selection)


# --- hotkey ---------------------------------------------------------------------
def parse_hotkey(text: str) -> str:
    """'Ctrl+Alt+A' -> '<Control><Alt>a', the form GNOME uses. Letters, digits and F1-F12."""
    *mods, key = [p.strip().lower() for p in text.split("+")]
    prefix = "".join(_MODS[m] for m in mods)
    if len(key) == 1 and key.isascii() and key.isalnum():
        return prefix + key
    if key.startswith("f") and key[1:].isdigit() and 1 <= int(key[1:]) <= 12:
        return prefix + key.upper()
    raise ValueError(f"Unsupported hotkey key: {key}")


def read_selection_command() -> str:
    from .config import PROJECT_ROOT
    return shlex.join([sys.executable, str(PROJECT_ROOT / "run_read_aloud.pyw"), "--read-selection"])


def _gsettings(*args: str) -> str:
    return subprocess.run(["gsettings", *args], check=True, capture_output=True, text=True, timeout=10).stdout.strip()


def _shortcut_paths() -> list[str]:
    value = _gsettings("get", MEDIA_KEYS, "custom-keybindings")
    return ast.literal_eval(value.removeprefix("@as "))


def register_shortcut(hotkey: str) -> None:
    """Add or update our GNOME shortcut. The user's other shortcuts stay as they are."""
    for key, value in (("name", "Read Aloud: read the selection"), ("command", read_selection_command()),
                       ("binding", parse_hotkey(hotkey))):
        _gsettings("set", SHORTCUT_SCHEMA, key, value)
    paths = _shortcut_paths()
    if SHORTCUT_PATH not in paths:
        _gsettings("set", MEDIA_KEYS, "custom-keybindings", str(paths + [SHORTCUT_PATH]))


def unregister_shortcut() -> None:
    paths = _shortcut_paths()
    if SHORTCUT_PATH in paths:
        _gsettings("set", MEDIA_KEYS, "custom-keybindings", str([p for p in paths if p != SHORTCUT_PATH]))
    _gsettings("reset-recursively", SHORTCUT_SCHEMA)


class HotkeyThread(threading.Thread):
    """Same interface as the Windows version. The key press arrives through the local bridge,
    so on_press is not used. The shortcut stays registered after quitting: it then starts the app."""

    def __init__(self, hotkey: str, on_press: Callable[[], None], on_fail: Callable[[str], None]):
        super().__init__(daemon=True, name="read-aloud-hotkey")
        self.hotkey, self.on_fail = hotkey, on_fail

    def run(self) -> None:
        try:
            if "GNOME" not in os.environ.get("XDG_CURRENT_DESKTOP", "").upper() or not shutil.which("gsettings"):
                raise RuntimeError("this desktop is not GNOME")
            register_shortcut(self.hotkey)
            log.info("hotkey: GNOME shortcut set to %s", self.hotkey)
        except Exception as exc:
            log.warning("hotkey: %s; command for a manual shortcut: %s", exc, read_selection_command())
            self.on_fail("add a keyboard shortcut in your system settings. The command is in the README.")

    def stop(self) -> None:
        pass
