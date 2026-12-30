import pytest

from read_aloud import linuxapi


def test_parse_hotkey():
    assert linuxapi.parse_hotkey("Ctrl+Alt+A") == "<Control><Alt>a"
    assert linuxapi.parse_hotkey("Shift+F9") == "<Shift>F9"
    with pytest.raises(ValueError):
        linuxapi.parse_hotkey("Ctrl+Space")


def _fake_gsettings(monkeypatch, current):
    calls = []

    def fake(*args):
        calls.append(args)
        return current if args[0] == "get" else ""
    monkeypatch.setattr(linuxapi, "_gsettings", fake)
    return calls


def test_shortcut_keeps_the_users_other_shortcuts(monkeypatch):
    calls = _fake_gsettings(monkeypatch, "['/other/']")
    linuxapi.register_shortcut("Ctrl+Alt+A")
    assert calls[-1] == ("set", linuxapi.MEDIA_KEYS, "custom-keybindings", str(["/other/", linuxapi.SHORTCUT_PATH]))


def test_shortcut_with_an_empty_list_and_removal(monkeypatch):
    calls = _fake_gsettings(monkeypatch, "@as []")
    linuxapi.register_shortcut("Ctrl+Alt+A")
    assert calls[-1][-1] == str([linuxapi.SHORTCUT_PATH])
    calls = _fake_gsettings(monkeypatch, str(["/other/", linuxapi.SHORTCUT_PATH]))
    linuxapi.unregister_shortcut()
    assert ("set", linuxapi.MEDIA_KEYS, "custom-keybindings", "['/other/']") in calls
