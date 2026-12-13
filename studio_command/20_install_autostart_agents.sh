#!/bin/bash
set -e

CMD_DIR="$HOME/Desktop/Studio_Command"
LOG_DIR="$CMD_DIR/02_scratch_cache/logs"
AGENT_DIR="$HOME/Library/LaunchAgents"
PY_BIN=$(which python3)

mkdir -p "$LOG_DIR" "$AGENT_DIR"

# 1. LaunchAgent for :8001 FastAPI Studio Server
cat << PLIST > "$AGENT_DIR/com.jinxd.studio.server.plist"
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.jinxd.studio.server</string>
  <key>ProgramArguments</key>
  <array>
    <string>$PY_BIN</string>
    <string>$CMD_DIR/11_studio_web_server.py</string>
  </array>
  <key>WorkingDirectory</key>
  <string>$CMD_DIR</string>
  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
  <true/>
  <key>StandardOutPath</key>
  <string>$LOG_DIR/server.out.log</string>
  <key>StandardErrorPath</key>
  <string>$LOG_DIR/server.err.log</string>
</dict>
</plist>
PLIST

# 2. LaunchAgent for 5 TB Vault Drop-Folder Watch Daemon
cat << PLIST > "$AGENT_DIR/com.jinxd.studio.watcher.plist"
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.jinxd.studio.watcher</string>
  <key>ProgramArguments</key>
  <array>
    <string>$PY_BIN</string>
    <string>$CMD_DIR/12_5tb_vault_watch_daemon.py</string>
  </array>
  <key>WorkingDirectory</key>
  <string>$CMD_DIR</string>
  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
  <true/>
  <key>StandardOutPath</key>
  <string>$LOG_DIR/watcher.out.log</string>
  <key>StandardErrorPath</key>
  <string>$LOG_DIR/watcher.err.log</string>
</dict>
</plist>
PLIST

launchctl unload "$AGENT_DIR/com.jinxd.studio.server.plist" 2>/dev/null || true
launchctl unload "$AGENT_DIR/com.jinxd.studio.watcher.plist" 2>/dev/null || true

launchctl load "$AGENT_DIR/com.jinxd.studio.server.plist"
launchctl load "$AGENT_DIR/com.jinxd.studio.watcher.plist"

echo "[OK] Both Studio_Command background services are installed and running!"
echo "     Server logs:  $LOG_DIR/server.out.log"
echo "     Watcher logs: $LOG_DIR/watcher.out.log"
