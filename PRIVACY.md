# Privacy policy

Read Aloud reads text aloud on your own PC. It has no account, no analytics and no telemetry,
and it never sends the text you read to anyone.

## Network connections

Read Aloud connects to the internet only when you ask it to:

| When | Where | What is sent |
|---|---|---|
| You agree to download the voice model (first start, or *Settings*) | `huggingface.co` (the Kokoro-82M model files) | An ordinary file download request. No text, no personal data. |
| You click *Download* for the smart-punctuation model | Your local Ollama program, which downloads the model from `ollama.com` | Ollama's own download request. No text. |

Everything else stays on your PC:

- The local bridge, used by the hotkey command and other programs on your computer, listens only on `127.0.0.1`
  and is not reachable from other computers.
- Smart punctuation talks only to Ollama on your own PC (`127.0.0.1:11434`).
- Logs stay on your PC and record text lengths, never the text itself.

## Removing Read Aloud

Run `./installer/install_linux.sh --uninstall` on Linux or `./installer/install_macos.sh --uninstall` on a Mac.

Questions: open an issue at https://github.com/Vats-Ankur/Read-Aloud/issues.
