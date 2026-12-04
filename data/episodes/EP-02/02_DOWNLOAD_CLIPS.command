#!/bin/zsh
set -euo pipefail

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"

if ! command -v yt-dlp >/dev/null 2>&1; then
  echo "ERROR: yt-dlp is not installed." >&2
  exit 2
fi

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
RAW_CLIPS="$SCRIPT_DIR/RAW_CLIPS"
mkdir -p "$RAW_CLIPS"
cd "$RAW_CLIPS"

FMT="bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"

yt-dlp -f "$FMT" -o "01_h-whO_wXmH8_%(title).40s.%(ext)s" "https://youtu.be/h-whO_wXmH8" ||
  yt-dlp -f "$FMT" -o "01_Fallback_%(title).40s.%(ext)s" "ytsearch1:Interrogation of Richard Taylor bodycam court"
yt-dlp -f "$FMT" -o "02_0Dlg13PY8wQ_%(title).40s.%(ext)s" "https://youtu.be/0Dlg13PY8wQ" ||
  yt-dlp -f "$FMT" -o "02_Fallback_%(title).40s.%(ext)s" "ytsearch1:Interrogation of Richard Taylor bodycam court"
yt-dlp -f "$FMT" -o "03_khH_J5iJdW8_%(title).40s.%(ext)s" "https://youtu.be/khH_J5iJdW8" ||
  yt-dlp -f "$FMT" -o "03_Fallback_%(title).40s.%(ext)s" "ytsearch1:Interrogation of Richard Taylor bodycam court"
