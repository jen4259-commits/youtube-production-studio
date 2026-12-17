#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -z "${UE:-}" ]]; then
  UE="$(python3 "$ROOT/../flagship_hybrid_preflight.py" --unreal-editor)"
fi
test -f "$UE" && test -x "$UE"
mkdir -p "$ROOT/Saved/FlagshipReceipts"
for stage in create_test_stage create_motion_sequence; do
  log="$ROOT/Saved/FlagshipReceipts/$stage.log"
  timeout 600s xvfb-run -a "$UE" "$ROOT/JiNXdFlagship.uproject" -run=pythonscript "-script=$ROOT/Scripts/$stage.py" -NullRHI -Unattended -NoSplash -NoSound -stdout -FullStdOutLogOutput >"$log" 2>&1 || { tail -30 "$log"; exit 1; }
  case "$stage" in
    create_test_stage) marker=FLAGSHIP_MAP_SAVED; output="$ROOT/Content/Flagship/Maps/AutomationTest.umap";;
    create_motion_sequence) marker=FLAGSHIP_SEQUENCE_SAVED; output="$ROOT/Content/Flagship/Sequences/MotionTest.uasset";;
  esac
  grep -aq "$marker" "$log"
  test -s "$output"
  sha256sum "$output"
done
echo CPU_STAGE_ARTIFACTS_VERIFIED
