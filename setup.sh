#!/bin/bash
# One-time setup in a fresh workspace
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
pip install --break-system-packages -q cairocffi espeakng-loader opencv-python-headless numpy requests beautifulsoup4 yt-dlp 2>&1 | grep -v WARN || true
mkdir -p ~/.fonts && cp "$DIR"/assets/fonts/*.ttf ~/.fonts/ && fc-cache -f >/dev/null
fc-list | grep -q "Inter Display" || echo "WARNING: Inter Display font missing (Latin text will fall back)"
echo "AMG setup OK"
