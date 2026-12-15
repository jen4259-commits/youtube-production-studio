#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "${1:?Pass the successful flagship_unreal project directory}" && pwd)"
CFG="$HOME/.jinxd-private/rclone.conf"
test -f "$CFG"
test -s "$ROOT/Content/Flagship/Maps/AutomationTest.umap"
test -s "$ROOT/Content/Flagship/Sequences/MotionTest.uasset"
TMP=$(mktemp -d)
trap 'rm -rf -- "$TMP"' EXIT
STAMP="$(date -u +%Y%m%dT%H%M%SZ)-$(basename "$TMP")"
DEST="gdrive5tb:JiNXd_Studio_5TB/Tools_And_Enhancements/Project_Backups/CrUsH-3D/$STAMP"
tar -C "$ROOT" -czf "$TMP/project.tar.gz" JiNXdFlagship.uproject Config Scripts Content Saved/FlagshipReceipts
HASH=$(sha256sum "$TMP/project.tar.gz" | cut -d' ' -f1)
rclone --config "$CFG" copyto "$TMP/project.tar.gz" "$DEST/project.tar.gz" --immutable
REMOTE=$(rclone --config "$CFG" cat "$DEST/project.tar.gz" | sha256sum | cut -d' ' -f1)
test "$HASH" = "$REMOTE"
printf '%s  project.tar.gz\n' "$HASH" > "$TMP/SHA256SUMS"
rclone --config "$CFG" copyto "$TMP/SHA256SUMS" "$DEST/SHA256SUMS" --immutable
echo "CLOUD_BACKUP_VERIFIED: $DEST $HASH"
