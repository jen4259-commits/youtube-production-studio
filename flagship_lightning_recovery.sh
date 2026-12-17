#!/usr/bin/env bash
# Explicit recovery check; never starts paid resources or deletes files.
set -u
ROOT="${JINXD_STUDIO_ROOT:-$HOME}"
UE="$ROOT/UnrealEngine/5.9.0/EngineInstall/Engine/Binaries/Linux/UnrealEditor"
CFG="$ROOT/.jinxd-private/rclone.conf"
failed=0
if test -x "$UE"; then
  echo "EDITOR_PRESENT"
  for binary in "$UE" "$(dirname "$UE")/libUnrealEditor-MainFrame.so"; do
    if output=$(ldd "$binary" 2>&1) && ! grep -q 'not found' <<< "$output"; then
      echo "DEPENDENCIES_OK: $(basename "$binary")"
    else
      echo "DEPENDENCIES_BLOCKED: $(basename "$binary")"
      failed=1
    fi
  done
else
  echo "EDITOR_MISSING"; failed=1
fi
for tool in xvfb-run Xvfb ffprobe rclone; do
  command -v "$tool" >/dev/null || { echo "MISSING_TOOL: $tool"; failed=1; }
done
if test -f "$CFG" && test ! -L "$CFG"; then
  if rclone --config "$CFG" lsd gdrive5tb:JiNXd_Studio_5TB >/dev/null; then
    echo "CLOUD_READ_OK"
  else
    echo "CLOUD_BLOCKED"; failed=1
  fi
else
  echo "PRIVATE_CONFIG_MISSING"; failed=1
fi
df -h "$ROOT"
exit "$failed"
