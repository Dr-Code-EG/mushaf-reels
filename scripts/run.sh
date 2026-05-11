#!/usr/bin/env bash
# MushafReels — launcher
set -e
cd "$(dirname "$0")/.."

if [ ! -d ".venv" ]; then
  echo "البيئة الافتراضية غير موجودة. ركّب أولاً:"
  echo "   bash scripts/install.sh"
  exit 1
fi

. .venv/bin/activate

# Try to set up fonts if not done
if command -v fc-cache >/dev/null 2>&1; then
  mkdir -p "$HOME/.fonts"
  cp -n app/data/fonts/*.ttf "$HOME/.fonts/" 2>/dev/null || true
  fc-cache -f "$HOME/.fonts" >/dev/null 2>&1 || true
fi

# Try to open the dashboard automatically on Termux
if command -v termux-open-url >/dev/null 2>&1; then
  (sleep 2 && termux-open-url "http://127.0.0.1:8765") &
fi

exec python -m app.main
