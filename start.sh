#!/bin/bash
# 下載中文字型
mkdir -p /tmp/fonts
echo "Downloading Chinese font..."
curl -L "https://github.com/googlefonts/noto-cjk/raw/main/Sans/Variable/OTC/NotoSansCJK-VF.otf.ttc" \
     -o /tmp/fonts/NotoSansTC-Regular.ttf \
     --max-time 60 \
     --retry 3 \
     -f || echo "Font download failed, will use fallback"

echo "Starting server..."
gunicorn app:app --bind 0.0.0.0:$PORT
