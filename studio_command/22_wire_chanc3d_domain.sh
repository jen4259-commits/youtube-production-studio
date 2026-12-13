#!/bin/bash
set -e

DOMAIN="chanc3d.com"
SUBDOMAIN="https://chanc3d.com"
TUNNEL_NAME="chanc3d-studio"
LOCAL_URL="http://127.0.0.1:8001"
CF_DIR="$HOME/.cloudflared"

if ! command -v cloudflared >/dev/null 2>&1; then
    echo "=== [1/5] Installing cloudflared ($0.00) ==="
    brew install cloudflared
fi

echo "=== [2/5] Authenticating Cloudflare Account (Click 'Authorize' on $DOMAIN in browser) ==="
cloudflared tunnel login

echo "=== [3/5] Creating Named Tunnel '$TUNNEL_NAME' ==="
cloudflared tunnel create "$TUNNEL_NAME" || true
TUNNEL_ID=$(cloudflared tunnel list | awk -v name="$TUNNEL_NAME" '$0 ~ name {print $1; exit}')

if [ -z "$TUNNEL_ID" ]; then
    echo "[ERROR] Could not locate Tunnel ID for $TUNNEL_NAME."
    exit 1
fi

echo "=== [4/5] Writing Ingress Config & Routing DNS for $DOMAIN + $SUBDOMAIN ==="
mkdir -p "$CF_DIR"
cat << YAML > "$CF_DIR/config.yml"
tunnel: $TUNNEL_ID
credentials-file: $CF_DIR/$TUNNEL_ID.json

ingress:
  - hostname: $DOMAIN
    service: $LOCAL_URL
  - hostname: $SUBDOMAIN
    service: $LOCAL_URL
  - service: http_status:404
YAML

cloudflared tunnel route dns "$TUNNEL_NAME" "$DOMAIN"
cloudflared tunnel route dns "$TUNNEL_NAME" "$SUBDOMAIN"

echo "=== [5/5] Installing 24/7 Background LaunchAgent Service ==="
sudo cloudflared service install || cloudflared service install
echo "[DONE] https://$DOMAIN and https://$SUBDOMAIN are now wired to $LOCAL_URL ($0.00/mo)!"
