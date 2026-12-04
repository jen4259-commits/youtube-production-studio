#!/bin/zsh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
EP="${1:-EP-26}"
shift || true

exec "$PROJECT_DIR/scripts/run_assemble_all_v10.command" \
  --ep "$EP" \
  --dir "$PROJECT_DIR/data/episodes" \
  --host-media "$PROJECT_DIR/data/host_media" \
  --master-media "$PROJECT_DIR/data/master_media" \
  --dry-run \
  "$@"
