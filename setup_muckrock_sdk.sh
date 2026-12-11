#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
runtime="$HOME/Library/Application Support/JiN-Xd Studio"
sdk="$runtime/muckrock-sdk"
compatible() {
  [[ -x "$1" ]] && "$1" -c 'import sys; sys.exit(not ((3,10) <= sys.version_info[:2] <= (3,12)))' >/dev/null 2>&1
}
if ! compatible "$sdk/bin/python"; then
  if [[ -e "$sdk" ]]; then
    echo "An incompatible SDK directory already exists; left untouched."
    exit 1
  fi
  selected=""
  for candidate in "$(command -v python3.12 || true)" "$(command -v python3.11 || true)" "$(command -v python3.10 || true)" \
    "$runtime/whisper/bin/python" "$runtime/voice/bin/python" \
    /opt/homebrew/opt/python@3.12/bin/python3.12 /opt/homebrew/opt/python@3.11/bin/python3.11 \
    /usr/local/opt/python@3.12/bin/python3.12 /usr/local/opt/python@3.11/bin/python3.11 \
    /Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12 /Library/Frameworks/Python.framework/Versions/3.11/bin/python3.11; do
    if compatible "$candidate"; then selected="$candidate"; break; fi
  done
  if [[ -z "$selected" ]]; then
    echo "No existing Python 3.10–3.12 found. No software installed or existing environments changed."
    exit 1
  fi
  echo "Using existing compatible interpreter: $selected"
  "$selected" -m venv "$sdk"
fi
"$sdk/bin/python" --version
if ! "$sdk/bin/python" -c 'from importlib.metadata import version; assert version("python-muckrock") == "2.3.0"; from keyring.backends.macOS import Keyring' >/dev/null 2>&1; then
  "$sdk/bin/python" -m pip install "python-muckrock==2.3.0" "keyring==25.7.0"
fi
"$sdk/bin/python" muckrock_sdk.py
