#!/bin/bash
# Build and install Read Aloud for the current user on a Mac with an Apple chip (macOS 14 or later).
#
#   ./installer/install_macos.sh                  install or update, then start it
#   ./installer/install_macos.sh --no-autostart   do not start it when you log in
#   ./installer/install_macos.sh --uninstall      remove it (asks before deleting settings and voice)
#
# The app is built on your own Mac. Nothing needs sudo.
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ID="io.github.vats-ankur.read-aloud"
APP="$HOME/Applications/Read Aloud.app"
AGENT="$HOME/Library/LaunchAgents/$ID.plist"
DATA="$HOME/Library/Application Support/Read Aloud"
WORK="$SRC/build/macos"

stop_app() { pkill -U "$(id -u)" -f "^$APP/Contents/MacOS/" 2>/dev/null || true; }

if [ "$(id -u)" -eq 0 ]; then echo "Run this as your normal user, not with sudo."; exit 1; fi

if [ "${1:-}" = "--uninstall" ]; then
    stop_app
    rm -rf "$APP"
    rm -f "$AGENT"
    if [ -d "$DATA" ]; then
        read -r -p "Delete your settings and the voice model too (about 340 MB)? [y/N] " answer || answer=n
        case "$answer" in [yY]*) rm -rf "$DATA" ;; esac
    fi
    echo "Read Aloud is removed."
    exit 0
fi

AUTO=1
if [ "${1:-}" = "--no-autostart" ]; then AUTO=0; fi

if [ "$(uname -m)" != "arm64" ] || [ "$(sw_vers -productVersion | cut -d. -f1)" -lt 14 ]; then
    echo "Read Aloud needs a Mac with an Apple chip (M1 or later) and macOS 14 or later."
    exit 1
fi

PYTHON=""
for p in python3.13 python3.12 python3.14 python3; do
    if command -v "$p" >/dev/null && "$p" -c 'import sys; sys.exit(not (3, 12) <= sys.version_info[:2] <= (3, 14))'; then
        PYTHON="$p"
        break
    fi
done
if [ -z "$PYTHON" ]; then
    echo "Python 3.12, 3.13 or 3.14 is needed. Install it from https://www.python.org/downloads/ and run this again."
    exit 1
fi

echo "1/3  Python libraries (a few minutes the first time)"
mkdir -p "$WORK"
[ -x "$WORK/venv/bin/python" ] || "$PYTHON" -m venv "$WORK/venv"
PY="$WORK/venv/bin/python"
"$PY" -m pip install --quiet --disable-pip-version-check --only-binary=:all: -r "$SRC/requirements-macos.txt"

echo "2/3  Building the app"
cd "$SRC"
collect=()
for pkg in $("$PY" -c "import importlib.util as u; print(*[p for p in ('kokoro_onnx','espeakng_loader','phonemizer','language_tags','segments','csvw') if u.find_spec(p)])"); do
    collect+=(--collect-all "$pkg")
done
sips -s format icns "$SRC/assets/icon512.png" --out "$WORK/read_aloud.icns" >/dev/null
"$PY" -m PyInstaller --noconfirm --clean --windowed --log-level ERROR --name "Read Aloud" \
    --osx-bundle-identifier "$ID" --icon "$WORK/read_aloud.icns" \
    --distpath "$WORK/dist" --workpath "$WORK/work" --specpath "$WORK" \
    --add-data "$SRC/assets/icon64.png:assets" --add-data "$SRC/assets/icon256.png:assets" \
    --add-data "$SRC/assets/icon512.png:assets" --exclude-module pytest --exclude-module tkinter \
    "${collect[@]}" run_read_aloud.pyw
BUILT="$WORK/dist/Read Aloud.app"
VERSION="$("$PY" -c 'import read_aloud; print(read_aloud.__version__)')"
plutil -replace LSUIElement -bool true "$BUILT/Contents/Info.plist"
plutil -replace CFBundleShortVersionString -string "$VERSION" "$BUILT/Contents/Info.plist"
codesign --force --deep --sign - "$BUILT"          # local signature; Info.plist changed after the build

echo "3/3  Installing to ~/Applications"
stop_app
mkdir -p "$HOME/Applications" "$(dirname "$AGENT")" "$DATA"
rm -rf "$APP"
mv "$BUILT" "$APP"
if [ -f "$SRC/models/kokoro-v1.0.onnx" ] && [ ! -f "$DATA/models/kokoro-v1.0.onnx" ]; then
    cp -R "$SRC/models" "$DATA/"
fi
if [ "$AUTO" = 1 ]; then
    cat > "$AGENT" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>$ID</string>
<key>ProgramArguments</key><array><string>/usr/bin/open</string><string>$APP</string></array>
<key>RunAtLoad</key><true/>
</dict></plist>
EOF
else
    rm -f "$AGENT"
fi
# An update changes the local signature, so macOS wants the Accessibility permission again.
tccutil reset Accessibility "$ID" >/dev/null 2>&1 || true
open "$APP"
echo "Done. Look for the Read Aloud icon in the menu bar."
echo "Select some text and press Control+Option+A. The first time, macOS asks for a permission:"
echo "turn on Read Aloud under System Settings > Privacy & Security > Accessibility, then try again."
