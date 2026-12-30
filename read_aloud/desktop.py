"""Picks the module that talks to the operating system: winapi on Windows, macapi on macOS, linuxapi on Linux.

All offer read_clipboard_text, grab_selected_text, parse_hotkey and HotkeyThread, plus two flags:
GRAB_ON_UI_THREAD  the selection must be read on the UI thread
TRACKS_MOUSE       mouse and window state are available, so MouseSelectionWatcher works
"""

import sys

IS_WINDOWS = sys.platform == "win32"

if IS_WINDOWS:
    from . import winapi as native
elif sys.platform == "darwin":
    from . import macapi as native
else:
    from . import linuxapi as native

__all__ = ["IS_WINDOWS", "native"]
