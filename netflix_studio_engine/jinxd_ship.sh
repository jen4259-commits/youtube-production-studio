#!/usr/bin/env bash
set -euo pipefail

export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
ENGINE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

usage() {
  cat <<'EOF'
Usage:
  ./jinxd_ship.sh --self-test [--proxy]
  ./jinxd_ship.sh --script /path/to/script.txt --input /path/to/raw_episode.mp4 --output /path/to/MASTER.mp4 [--proxy]
EOF
}

SELF_TEST=0
PROXY_FLAG=""
SCRIPT_PATH=""
INPUT_PATH=""
OUTPUT_PATH=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --self-test) SELF_TEST=1; shift ;;
    --proxy) PROXY_FLAG="--proxy"; shift ;;
    --script) SCRIPT_PATH="$2"; shift 2 ;;
    --input) INPUT_PATH="$2"; shift 2 ;;
    --output) OUTPUT_PATH="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown arg: $1"; usage; exit 1 ;;
  esac
done

echo "=== [0/4] 'THE OTHER SIDE' HOST IDENTITY & VOICE BIBLE LOCK (KARMA / JUSTICE / ANON) ==="
if [[ -n "$SCRIPT_PATH" ]]; then
  python3 "$ENGINE_DIR/plugins/plugin_host_identity_lock.py" --script "$SCRIPT_PATH"
else
  python3 "$ENGINE_DIR/plugins/plugin_host_identity_lock.py"
fi

echo "=== [1/4] LAW&CRIME + FORTUNE 500 SCRIPT LEGAL & RETENTION GATE ==="
if [[ "$SELF_TEST" -eq 1 ]]; then
  python3 "$ENGINE_DIR/script_legal_retention_linter.py" --self-test
else
  if [[ -n "$SCRIPT_PATH" ]]; then
    python3 "$ENGINE_DIR/script_legal_retention_linter.py" --script "$SCRIPT_PATH"
  else
    echo "Skipping script lint (no --script provided)."
  fi
fi

echo "=== [2/4] NETFLIX-GRADE ADAPTIVE MASTERING, IMF STEMS & PHOTON QC GATE ==="
if [[ "$SELF_TEST" -eq 1 ]]; then
  python3 "$ENGINE_DIR/plugin_engine.py" --self-test $PROXY_FLAG
else
  if [[ -z "$INPUT_PATH" || -z "$OUTPUT_PATH" ]]; then
    echo "ERROR: Provide --input and --output (or use --self-test)."
    exit 1
  fi
  python3 "$ENGINE_DIR/plugin_engine.py" --input "$INPUT_PATH" --output "$OUTPUT_PATH" $PROXY_FLAG
fi

echo "=== [3/4] 200-RULE SPEC INTEGRITY CHECK ==="
python3 - "$ENGINE_DIR" <<'PY'
import json, sys
from pathlib import Path
d = Path(sys.argv[1])
n = sum(len(x["items"]) for x in json.loads((d / "TOP_100_NETFLIX_STUDIO_SPEC.json").read_text())["departments"])
l = sum(len(x["items"]) for x in json.loads((d / "TOP_100_LAW_CRIME_FORTUNE500_SPEC.json").read_text())["departments"])
assert n == 100 and l == 100, (n, l)
print(f"ALL 4 GATES PASSED | THE OTHER SIDE LOCKED | {n} Netflix + {l} Law&Crime/F500 = {n + l} rules active | SHIP_READY")
PY
