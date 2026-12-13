#!/bin/bash
set -e

CMD_DIR="$HOME/Desktop/Studio_Command"
cd "$CMD_DIR"

echo "=== [1/3] Compiling All Studio_Command Python Modules ==="
for pyfile in "$CMD_DIR"/*.py; do
    /opt/homebrew/bin/python3 -m py_compile "$pyfile"
    echo "[COMPILED] $(basename "$pyfile")"
done

echo "=== [2/3] Checking Local CLI Engines & 5 TB Vault Status ($0.00) ==="
/opt/homebrew/bin/python3 "$CMD_DIR/01_zero_cost_enforcer.py"

echo "=== [3/3] Opening Executive Control Deck & Starting :8001 Bus ==="
if [ -f "$CMD_DIR/14_executive_control_deck.html" ]; then
    open "$CMD_DIR/14_executive_control_deck.html"
fi
/opt/homebrew/bin/python3 "$CMD_DIR/11_studio_web_server.py"
