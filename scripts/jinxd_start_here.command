#!/bin/zsh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
PYTHON="${PYTHON:-$PROJECT_DIR/.venv/bin/python}"

if [[ ! -x "$PYTHON" ]]; then
  PYTHON="$(command -v python3 || true)"
fi

if [[ -z "$PYTHON" ]]; then
  echo "ERROR: Python 3 was not found." >&2
  exit 3
fi

EP="${1:-EP-26}"
shift || true

exec "$PROJECT_DIR/scripts/run_assemble_all_v10.command" \
  --ep "$EP" \
  --dir "$PROJECT_DIR/data/episodes" \
  --host-media "$PROJECT_DIR/data/host_media" \
  --master-media "$PROJECT_DIR/data/master_media" \
  --dry-run \
  "$@"
