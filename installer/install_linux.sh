#!/usr/bin/env bash
# Install Read Aloud for the current user on Ubuntu (tested on 26.04).
#
#   ./installer/install_linux.sh                  install or update, then start it
#   ./installer/install_linux.sh --no-autostart   do not start it when you sign in
#   ./installer/install_linux.sh --uninstall      remove it (asks before deleting the voice model)
#
# Everything goes into your home folder. Only missing Ubuntu packages need sudo.
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
CONF="${XDG_CONFIG_HOME:-$HOME/.config}"
BASE="$DATA/read-aloud"
APP="$BASE/app"
VENV="$BASE/venv"
PY="$VENV/bin/python"
BIN="$HOME/.local/bin/read-aloud"
MENU="$DATA/applications/read-aloud.desktop"
AUTOSTART="$CONF/autostart/read-aloud.desktop"
ICON="$DATA/icons/hicolor/256x256/apps/read-aloud.png"
SCRIPT="$DATA/nautilus/scripts/Read Aloud"

[ "$(id -u)" -ne 0 ] || { echo "Run this as your normal user, not with sudo."; exit 1; }

stop_app() { pkill -u "$(id -u)" -f "^$PY $APP/run_read_aloud.pyw" 2>/dev/null || true; }

if [ "${1:-}" = "--uninstall" ]; then
    stop_app
    if [ -x "$PY" ]; then
        (cd "$APP" && "$PY" -c "from read_aloud import linuxapi; linuxapi.unregister_shortcut()") 2>/dev/null || true
    fi
    rm -rf "$APP" "$VENV"
    rm -f "$BIN" "$MENU" "$AUTOSTART" "$ICON" "$SCRIPT"
    if [ -d "$BASE/models" ]; then
        read -r -p "Delete the voice model too (about 340 MB)? [y/N] " answer || answer=n
        case "$answer" in [yY]*) rm -rf "$BASE/models" ;; esac
    fi
    echo "Read Aloud is removed. Your settings are still in $CONF/read-aloud."
    exit 0
fi

AUTO=1
[ "${1:-}" = "--no-autostart" ] && AUTO=0

echo "1/4  Ubuntu packages"
missing=()
for p in python3-venv libportaudio2 libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 \
         libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 libxcb-xkb1 libxkbcommon-x11-0 libegl1 libgl1 \
         libfontconfig1 libdbus-1-3 libnotify-bin; do
    status="$(dpkg-query -W -f='${Status}' "$p" 2>/dev/null || true)"
    [[ "$status" == *"ok installed"* ]] || missing+=("$p")
done
if [ ${#missing[@]} -gt 0 ]; then
    echo "     installing: ${missing[*]}"
    sudo apt-get update -qq
    sudo apt-get install -y "${missing[@]}"
fi

echo "2/4  App files"
stop_app
mkdir -p "$BASE" "$(dirname "$BIN")" "$(dirname "$MENU")" "$(dirname "$ICON")" "$(dirname "$SCRIPT")" "$CONF/autostart"
rm -rf "$APP"
mkdir -p "$APP"
cp -R "$SRC/read_aloud" "$SRC/assets" "$SRC/run_read_aloud.pyw" "$SRC/requirements-linux.txt" "$SRC/LICENSE" "$APP/"
if [ -f "$SRC/models/kokoro-v1.0.onnx" ] && [ ! -f "$BASE/models/kokoro-v1.0.onnx" ]; then
    cp -R "$SRC/models" "$BASE/"
fi

echo "3/4  Python libraries (about 450 MB on disk, a few minutes the first time)"
[ -x "$PY" ] || python3 -m venv "$VENV"
"$PY" -m pip install --quiet --disable-pip-version-check --only-binary=:all: -r "$APP/requirements-linux.txt"

echo "4/4  Menu entry, command and autostart"
cp "$APP/assets/icon256.png" "$ICON"
cat > "$BIN" <<EOF
#!/bin/sh
exec "$PY" "$APP/run_read_aloud.pyw" "\$@"
EOF
chmod +x "$BIN"
cat > "$MENU" <<EOF
[Desktop Entry]
Type=Application
Name=Read Aloud
Comment=Read selected text aloud with a natural voice, offline
Exec="$BIN"
Icon=read-aloud
Categories=Utility;Accessibility;
Terminal=false
EOF
if [ "$AUTO" = 1 ]; then
    cp "$MENU" "$AUTOSTART"
    echo "X-GNOME-Autostart-Delay=5" >> "$AUTOSTART"
else
    rm -f "$AUTOSTART"
fi
cat > "$SCRIPT" <<EOF
#!/bin/sh
# Files app: right-click a .txt, .md, .docx or .pdf file > Scripts > Read Aloud
exec "$BIN" --read-file "\$1"
EOF
chmod +x "$SCRIPT"

if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    setsid "$BIN" >/dev/null 2>&1 < /dev/null &
    echo "Done. Read Aloud is starting: look for its icon in the top bar."
else
    echo "Done. Start Read Aloud from your applications menu."
fi
echo "Select some text and press Ctrl+Alt+A to hear it."
