"""Live check on a real Mac session: hotkey, selection grab and clipboard restore in TextEdit.

    build/macos/venv/bin/python tools/check_macos.py

The program running it needs the Accessibility permission."""

import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from read_aloud import macapi as mac  # noqa: E402

TEXT = "The quick brown fox jumps over the lazy dog."


def press(key: str, flags: int) -> None:
    for down in (True, False):
        event = mac.Quartz.CGEventCreateKeyboardEvent(None, mac.KEYCODES[key], down)
        mac.Quartz.CGEventSetFlags(event, flags)
        mac.Quartz.CGEventPost(mac.Quartz.kCGHIDEventTap, event)
        time.sleep(0.05)


app = QApplication([])
mac.prepare_app()
results, pressed = {}, []
results["accessibility permission"] = mac.has_permission()
hotkey = mac.HotkeyThread("Ctrl+Alt+A", lambda: pressed.append(1), lambda m: results.__setitem__("hotkey error", m))
hotkey.start()


def work():
    try:
        q = mac.Quartz
        press("a", q.kCGEventFlagMaskControl | q.kCGEventFlagMaskAlternate)
        time.sleep(1)
        results["hotkey arrives"] = bool(pressed)
        path = Path(tempfile.mkdtemp()) / "sample.txt"
        path.write_text(TEXT)
        subprocess.run(["open", "-a", "TextEdit", str(path)], check=True)
        time.sleep(6)
        front = mac.AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
        print("front app:", front.localizedName() if front else None)
        press("a", q.kCGEventFlagMaskCommand)
        time.sleep(0.5)
        mac._restore([{mac.AppKit.NSPasteboardTypeString: mac.AppKit.NSData.dataWithBytes_length_(b"my clipboard", 12)}])
        results["selection grabbed"] = mac.grab_selected_text().strip() == TEXT
        results["clipboard restored"] = mac.read_clipboard_text() == "my clipboard"
        w = mac.window_under_cursor()
        print("window under pointer:", w, mac.window_class(w), mac.window_rect(w))
    except Exception as exc:
        results["error"] = repr(exc)
    done.set()


done = threading.Event()
threading.Thread(target=work, daemon=True).start()
timer = QTimer(interval=100, timeout=lambda: done.is_set() and app.quit())
timer.start()
QTimer.singleShot(40000, app.quit)
app.exec()
hotkey.stop()
subprocess.run(["pkill", "-x", "TextEdit"], check=False)
for name, value in results.items():
    print(f"{name}: {value}")
sys.exit(0 if all(results.get(k) is True for k in ("hotkey arrives", "selection grabbed", "clipboard restored")) else 1)
