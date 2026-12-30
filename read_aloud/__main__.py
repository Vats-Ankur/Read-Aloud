"""Start Read Aloud.

    pythonw -m read_aloud                     start the tray app
    pythonw -m read_aloud --read-file PATH    read a .txt/.md/.docx/.pdf file (File Explorer menu)
    python  -m read_aloud --read-selection    read the selected text (the Linux hotkey runs this)
"""

import argparse
import logging
import os
import sys
import time

from .config import PROJECT_ROOT, Settings


def setup_logging() -> None:
    """Log what the app decides (never the text it reads) to logs\\read_aloud.log."""
    log_dir = PROJECT_ROOT / "logs" if not getattr(sys, "frozen", False) else None
    if log_dir is None:
        from .config import APP_DIR
        log_dir = APP_DIR / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=log_dir / "read_aloud.log", level=logging.INFO, encoding="utf-8",
                        format="%(asctime)s %(levelname)s %(message)s")
    # The pronunciation library warns on every sentence about a harmless word-count check.
    logging.getLogger("phonemizer").setLevel(logging.ERROR)


def show_error(message: str) -> None:
    """Show a problem from a command that runs without a window."""
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, message, "Read Aloud", 0x30)
        return
    import subprocess
    print(message, file=sys.stderr)
    if sys.platform == "darwin":      # the message is an argument, never part of the script
        cmd = ["osascript", "-e", "on run argv", "-e", 'display notification (item 1 of argv) with title "Read Aloud"',
               "-e", "end run", message]
    else:
        cmd = ["notify-send", "Read Aloud", message]
    try:
        subprocess.run(cmd, timeout=5, check=False)
    except (OSError, subprocess.SubprocessError):
        pass


def read_selection() -> int:
    from . import client
    try:
        client.read_selection(Settings.load().bridge_port)
        return 0
    except Exception as exc:
        logging.exception("read-selection failed")
        show_error(str(exc))
        return 1


def read_file(path: str) -> int:
    """Extract a file's text and hand it to the running app (starting it if needed)."""
    from . import client
    from .files import extract_text
    try:
        text = extract_text(path)
        if not text.strip():
            raise ValueError("The file has no readable text.")
        client.send_text(text, Settings.load().bridge_port, source="explorer")
        return 0
    except Exception as exc:  # show the problem; this runs without a console window
        logging.exception("read-file failed")
        show_error(str(exc))
        return 1


def wait_for_tray(app, seconds: float = 15) -> bool:
    """After signing in to Linux, the panel may load later than this app: give it some time."""
    from PySide6.QtWidgets import QSystemTrayIcon
    end = time.monotonic() + (0 if sys.platform == "win32" else seconds)
    while not QSystemTrayIcon.isSystemTrayAvailable():
        if time.monotonic() >= end:
            return False
        app.processEvents()
        time.sleep(0.25)
    return True


def run_app() -> int:
    if sys.platform.startswith("linux") and os.environ.get("DISPLAY"):
        # Under Wayland, only X11 windows (through XWayland) can stay on top, choose their place
        # and see the selection of other apps.
        os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
    from PySide6.QtCore import QDir, QLockFile
    from PySide6.QtWidgets import QApplication, QMessageBox

    from . import APP_NAME
    from .app import ReadAloudApp

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    if sys.platform == "darwin":
        import certifi

        from .macapi import prepare_app
        prepare_app()
        os.environ.setdefault("SSL_CERT_FILE", certifi.where())   # Python on a Mac may have no certificates
    from .ui import app_icon
    app.setWindowIcon(app_icon())          # settings, dialogs and message boxes show the logo

    lock = QLockFile(QDir.temp().filePath("read-aloud.lock"))
    if not lock.tryLock(100):
        QMessageBox.information(None, APP_NAME, "Read Aloud is already running. Look for its icon in the system tray.")
        return 0
    if not wait_for_tray(app):
        if sys.platform == "win32":
            QMessageBox.critical(None, APP_NAME, "No system tray was found.")
            return 1
        logging.warning("no system tray: the hotkey and the browser extension still work")

    read_aloud = ReadAloudApp(app)  # noqa: F841  (keeps the app objects alive)
    return app.exec()


def main() -> int:
    from .config import migrate_legacy_folders
    if sys.platform == "win32":
        migrate_legacy_folders()   # before logging creates the new folder
    setup_logging()
    parser = argparse.ArgumentParser(prog="read_aloud")
    parser.add_argument("--read-file", metavar="PATH", help="read a .txt, .md, .docx or .pdf file aloud")
    parser.add_argument("--read-selection", action="store_true", help="read the selected text aloud")
    args = parser.parse_args()
    if args.read_file:
        return read_file(args.read_file)
    if args.read_selection:
        return read_selection()
    return run_app()


if __name__ == "__main__":
    sys.exit(main())
