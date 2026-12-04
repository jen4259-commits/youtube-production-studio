#!/bin/zsh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
ASSEMBLER="$SCRIPT_DIR/assemble_all_episodes_v10.py"

if [[ ! -f "$ASSEMBLER" ]]; then
  echo "ERROR: Assembler not found: $ASSEMBLER" >&2
  exit 2
fi

if [[ -x "$PROJECT_DIR/.venv/bin/python" ]]; then
  PYTHON="$PROJECT_DIR/.venv/bin/python"
else
  PYTHON="$(command -v python3 || true)"
fi

if [[ -z "$PYTHON" ]]; then
  echo "ERROR: Python 3 was not found." >&2
  exit 3
fi

exec "$PYTHON" "$ASSEMBLER" "$@"
