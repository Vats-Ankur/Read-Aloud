<p align="center"><img src="assets/banner.png" alt="Read Aloud" width="100%"></p>

# Read Aloud for Linux and macOS

Select text and hear it read aloud in a natural, human-sounding voice.
Everything runs **offline on your computer**, using the open [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) voice model.
There is no cloud service, no account and no API key.

> [!IMPORTANT]
> **This branch is only the Linux and macOS app, and it is experimental.** The Windows app, the browser extensions
> and the Word and Outlook add-ins are separate: see the [main branch](https://github.com/Vats-Ankur/Read-Aloud).

## Requirements

| | Linux | macOS |
|---|---|---|
| System | Ubuntu 26.04 with its standard GNOME desktop | macOS 14 or later |
| Processor | 64-bit Intel or AMD | Apple chip (M1 or later). Intel Macs are not supported |
| Python | Included in Ubuntu | 3.12, 3.13 or 3.14 from [python.org](https://www.python.org/downloads/) |
| Internet | To install, and once to download the voice (about 340 MB) | Same |

No graphics card is needed.

## Install

```bash
git clone --branch linux-macos https://github.com/Vats-Ankur/Read-Aloud.git
cd Read-Aloud
```

Then, on Ubuntu:

```bash
./installer/install_linux.sh
```

Or on a Mac:

```bash
./installer/install_macos.sh
```

The app starts by itself and offers to download its voice model. It also starts when you sign in; add
`--no-autostart` to the install command if you don't want that. To update, run `git pull` and install again.
To remove the app, run the same script with `--uninstall`.

**On a Mac, give it permission once.** The first time you read a selection, macOS asks you to turn on Read Aloud
under *System Settings > Privacy & Security > Accessibility*. The app needs this to copy the text you selected.
macOS asks again after each update.

## Use

| | Linux | macOS |
|---|---|---|
| Read the selected text | **Ctrl+Alt+A** | **Control+Option+A** |
| Floating button after selecting | Bottom centre of the screen | Next to the pointer |
| Read a file (`.txt`, `.md`, `.docx`, `.pdf`) | Files app: right-click > *Scripts > Read Aloud*, or the top bar icon | Menu bar icon > *Read a file…* |
| Voice, speed and hotkey | Top bar icon > *Settings…* | Menu bar icon > *Settings…* |

Good to know on Linux:

- The app starts when you sign in, and restarts by itself after a crash. If you choose *Quit*, it stays closed until
  you open it again, press the hotkey or sign in. Check it with `systemctl --user status read-aloud`.
- Linux keeps the last selection, so the hotkey may read earlier text when nothing is selected.
- On a desktop other than GNOME, add a keyboard shortcut yourself that runs `~/.local/bin/read-aloud --read-selection`.

## How it differs from the Windows app

The reading, voice and window code is shared. Only one small module per system differs:

| File | What it does |
|---|---|
| `read_aloud/linuxapi.py` | Reads the Linux selection buffer and sets a GNOME keyboard shortcut |
| `read_aloud/macapi.py` | Copies the selection with Cmd+C and restores the clipboard; registers the hotkey |
| `read_aloud/winapi.py` | The Windows version, kept so the shared code stays the same on every branch |
| `read_aloud/desktop.py` | Picks the right one |

GitHub Actions installs and tests the app on Ubuntu and macOS after every push to this branch.

## Privacy

Text never leaves your computer. See [PRIVACY.md](PRIVACY.md).

## License

Copyright (C) 2026 Ankur Vats. Read Aloud is free software under the
[GNU General Public License v3.0](LICENSE). The Kokoro-82M voice model is Apache-2.0.
