"""macOS helpers: grab the selected text, global hotkey, mouse and window state.

Grabbing works as on Windows: press Cmd+C in the front app, read the copied text, then put the
clipboard back. macOS allows that only after the user turns on Read Aloud under
System Settings > Privacy & Security > Accessibility. The hotkey itself needs no permission.
"""

from __future__ import annotations

import ctypes
import logging
import os
import time
from typing import Callable

import AppKit
import ApplicationServices as AX
import Quartz

log = logging.getLogger("read_aloud")
GRAB_ON_UI_THREAD = False
TRACKS_MOUSE = True

# Virtual key codes of the ANSI keyboard (Carbon Events.h).
KEYCODES = {
    "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7, "c": 8, "v": 9, "b": 11, "q": 12, "w": 13,
    "e": 14, "r": 15, "y": 16, "t": 17, "1": 18, "2": 19, "3": 20, "4": 21, "6": 22, "5": 23, "9": 25, "7": 26,
    "8": 28, "0": 29, "o": 31, "u": 32, "i": 34, "p": 35, "l": 37, "j": 38, "k": 40, "n": 45, "m": 46,
    "f1": 122, "f2": 120, "f3": 99, "f4": 118, "f5": 96, "f6": 97, "f7": 98, "f8": 100, "f9": 101, "f10": 109,
    "f11": 103, "f12": 111,
}
CMD, SHIFT, OPTION, CONTROL = 0x0100, 0x0200, 0x0800, 0x1000
_MODS = {"ctrl": CONTROL, "control": CONTROL, "alt": OPTION, "option": OPTION, "shift": SHIFT, "win": CMD, "cmd": CMD}
_last_app = None      # the app the user was in before clicking our button


def prepare_app() -> None:
    """Live in the menu bar only: no Dock icon, and no taking over the front app's menus."""
    AppKit.NSApplication.sharedApplication().setActivationPolicy_(AppKit.NSApplicationActivationPolicyAccessory)


def has_permission(ask: bool = False) -> bool:
    return bool(AX.AXIsProcessTrustedWithOptions({AX.kAXTrustedCheckOptionPrompt: ask}))


# --- clipboard ------------------------------------------------------------------
def _pasteboard():
    return AppKit.NSPasteboard.generalPasteboard()


def _snapshot() -> list[dict]:
    items = []
    for item in _pasteboard().pasteboardItems() or []:
        data = {kind: item.dataForType_(kind) for kind in item.types()}
        items.append({kind: value for kind, value in data.items() if value is not None})
    return items


def _restore(saved: list[dict]) -> None:
    board = _pasteboard()
    board.clearContents()
    items = []
    for data in saved:
        item = AppKit.NSPasteboardItem.alloc().init()
        for kind, value in data.items():
            item.setData_forType_(value, kind)
        items.append(item)
    if items:
        board.writeObjects_(items)


def read_clipboard_text() -> str:
    return str(_pasteboard().stringForType_(AppKit.NSPasteboardTypeString) or "")


# --- selection --------------------------------------------------------------------
def _wait_for_modifiers_released(timeout: float = 1.5) -> None:
    """The hotkey's Control/Option may still be held; Cmd+C must not become Ctrl+Option+Cmd+C."""
    held = (AppKit.NSEventModifierFlagControl | AppKit.NSEventModifierFlagOption
            | AppKit.NSEventModifierFlagShift | AppKit.NSEventModifierFlagCommand)
    end = time.monotonic() + timeout
    while time.monotonic() < end and AppKit.NSEvent.modifierFlags() & held:
        time.sleep(0.02)


def _send_cmd_c() -> None:
    source = Quartz.CGEventSourceCreate(Quartz.kCGEventSourceStateCombinedSessionState)
    for down in (True, False):
        event = Quartz.CGEventCreateKeyboardEvent(source, KEYCODES["c"], down)
        Quartz.CGEventSetFlags(event, Quartz.kCGEventFlagMaskCommand)
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)


def grab_selected_text(timeout: float = 0.8) -> str:
    """Copy the selection in the front app and return it; the clipboard is put back afterwards."""
    if not has_permission(ask=True):
        raise PermissionError("turn on Read Aloud in System Settings > Privacy & Security > Accessibility, "
                              "then try again")
    if foreground_is_own_process() and _last_app is not None:
        _last_app.activateWithOptions_(0)       # clicking our button brought us forward: go back
        time.sleep(0.15)
    _wait_for_modifiers_released()
    saved = _snapshot()
    before = _pasteboard().changeCount()
    _send_cmd_c()
    end = time.monotonic() + timeout
    while _pasteboard().changeCount() == before:
        if time.monotonic() > end:
            return ""
        time.sleep(0.015)
    time.sleep(0.03)                            # let the app finish writing all its formats
    text = read_clipboard_text()
    _restore(saved)
    return text


# --- mouse and windows --------------------------------------------------------------
def left_button_down() -> bool:
    return bool(AppKit.NSEvent.pressedMouseButtons() & 1)


def double_click_ms() -> int:
    return int(AppKit.NSEvent.doubleClickInterval() * 1000)


def _window_info(window: int) -> dict | None:
    info = Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionIncludingWindow, window) if window else None
    return info[0] if info else None


def window_under_cursor() -> int:
    """The front-most window under the pointer. Also remembers which app the user is in."""
    global _last_app
    front = AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
    if front is not None and front.processIdentifier() != os.getpid():
        _last_app = front
    point = Quartz.CGEventGetLocation(Quartz.CGEventCreate(None))
    options = Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements
    for info in Quartz.CGWindowListCopyWindowInfo(options, Quartz.kCGNullWindowID) or []:
        b = info["kCGWindowBounds"]
        if b["X"] <= point.x < b["X"] + b["Width"] and b["Y"] <= point.y < b["Y"] + b["Height"]:
            return int(info["kCGWindowNumber"])
    return 0


def window_class(window: int) -> str:
    """The name of the app that owns the window ("" for the desktop)."""
    info = _window_info(window)
    return str(info.get("kCGWindowOwnerName", "")) if info else ""


def window_rect(window: int) -> tuple[int, int, int, int]:
    info = _window_info(window)
    if not info:
        return 0, 0, 0, 0
    b = info["kCGWindowBounds"]
    return int(b["X"]), int(b["Y"]), int(b["X"] + b["Width"]), int(b["Y"] + b["Height"])


def window_is_own(window: int) -> bool:
    info = _window_info(window)
    return bool(info) and int(info["kCGWindowOwnerPID"]) == os.getpid()


def foreground_is_own_process() -> bool:
    front = AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
    return front is not None and front.processIdentifier() == os.getpid()


# --- global hotkey ----------------------------------------------------------------------
def parse_hotkey(text: str) -> tuple[int, int]:
    """'Ctrl+Alt+A' -> (Carbon modifiers, key code). Alt is the Option key; Cmd also works."""
    *mods, key = [p.strip().lower() for p in text.split("+")]
    modifiers = 0
    for m in mods:
        modifiers |= _MODS[m]
    if key not in KEYCODES:
        raise ValueError(f"Unsupported hotkey key: {key}")
    return modifiers, KEYCODES[key]


class _HotKeyID(ctypes.Structure):
    _fields_ = [("signature", ctypes.c_uint32), ("id", ctypes.c_uint32)]


class _EventType(ctypes.Structure):
    _fields_ = [("eventClass", ctypes.c_uint32), ("eventKind", ctypes.c_uint32)]


_HANDLER = ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)


def _carbon():
    lib = ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")
    p, u32 = ctypes.c_void_p, ctypes.c_uint32
    lib.GetApplicationEventTarget.restype, lib.GetApplicationEventTarget.argtypes = p, []
    lib.InstallEventHandler.argtypes = [p, _HANDLER, ctypes.c_ulong, ctypes.POINTER(_EventType), p, ctypes.POINTER(p)]
    lib.RegisterEventHotKey.argtypes = [u32, u32, _HotKeyID, p, u32, ctypes.POINTER(p)]
    lib.UnregisterEventHotKey.argtypes = [p]
    lib.RemoveEventHandler.argtypes = [p]
    return lib


class HotkeyThread:
    """Same interface as the Windows version, but macOS delivers hotkeys to the app's own event
    loop, so there is no thread: start() must be called from the UI thread."""

    def __init__(self, hotkey: str, on_press: Callable[[], None], on_fail: Callable[[str], None]):
        self.hotkey, self.on_press, self.on_fail = hotkey, on_press, on_fail
        self._key, self._handler = ctypes.c_void_p(), ctypes.c_void_p()
        self._callback = _HANDLER(self._pressed)         # must stay referenced while registered

    def _pressed(self, _next, _event, _data) -> int:
        self.on_press()
        return 0

    def start(self) -> None:
        try:
            modifiers, key = parse_hotkey(self.hotkey)
        except (ValueError, KeyError):
            self.on_fail(f"{self.hotkey} is not a valid hotkey.")
            return
        self._lib = _carbon()
        target = self._lib.GetApplicationEventTarget()
        pressed = _EventType(int.from_bytes(b"keyb", "big"), 5)      # kEventHotKeyPressed
        status = self._lib.InstallEventHandler(target, self._callback, 1, ctypes.byref(pressed), None,
                                               ctypes.byref(self._handler))
        if status == 0:
            hotkey_id = _HotKeyID(int.from_bytes(b"RdAl", "big"), 1)
            status = self._lib.RegisterEventHotKey(key, modifiers, hotkey_id, target, 0, ctypes.byref(self._key))
        if status != 0:
            self.on_fail(f"{self.hotkey} is already used by another program.")
            return
        log.info("hotkey: registered %s", self.hotkey)

    def stop(self) -> None:
        if self._key:
            self._lib.UnregisterEventHotKey(self._key)
            self._key = ctypes.c_void_p()
        if self._handler:
            self._lib.RemoveEventHandler(self._handler)
            self._handler = ctypes.c_void_p()
