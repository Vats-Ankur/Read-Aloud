import sys

import pytest

if sys.platform != "darwin":
    pytest.skip("macOS only", allow_module_level=True)

from read_aloud import macapi  # noqa: E402


def test_parse_hotkey():
    assert macapi.parse_hotkey("Ctrl+Alt+A") == (macapi.CONTROL | macapi.OPTION, 0)
    assert macapi.parse_hotkey("Cmd+Shift+F9") == (macapi.CMD | macapi.SHIFT, 101)
    with pytest.raises(ValueError):
        macapi.parse_hotkey("Ctrl+Space")


def test_clipboard_snapshot_and_restore_round_trip():
    kind = macapi.AppKit.NSPasteboardTypeString
    before = macapi._snapshot()
    macapi._restore([{kind: macapi.AppKit.NSData.dataWithBytes_length_(b"first", 5)}])
    saved = macapi._snapshot()
    macapi._restore([{kind: macapi.AppKit.NSData.dataWithBytes_length_(b"second", 6)}])
    assert macapi.read_clipboard_text() == "second"
    macapi._restore(saved)
    assert macapi.read_clipboard_text() == "first"
    macapi._restore(before)
