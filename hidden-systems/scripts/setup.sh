#!/usr/bin/env bash
# Hidden Systems — tek komutla kurulum.
#   bash scripts/setup.sh
# 1) Node bağımlılıkları  2) eSpeak NG (ücretsiz seslendirme)  3) .env  4) test render
set -euo pipefail
cd "$(dirname "$0")/.."

echo "› npm bağımlılıkları"
npm ci

if ! command -v espeak-ng >/dev/null 2>&1; then
  echo "› eSpeak NG kuruluyor"
  if command -v apt-get >/dev/null 2>&1; then
    SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo"
    $SUDO apt-get install -y espeak-ng || ($SUDO apt-get update && $SUDO apt-get install -y espeak-ng)
  elif command -v brew >/dev/null 2>&1; then
    brew install espeak-ng
  else
    echo "! eSpeak NG'yi elle kurun: https://github.com/espeak-ng/espeak-ng" >&2
  fi
fi

if [ ! -f .env ]; then
  cp .env.example .env
  echo "› .env oluşturuldu (Fish Audio kullanılacaksa anahtarları girin)"
fi

# Remotion kendi tarayıcısını indiremiyorsa (kısıtlı ağ) bilinen Chromium yollarını dene
if ! grep -q '^REMOTION_BROWSER_EXECUTABLE=.\+' .env; then
  for b in /opt/pw-browsers/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell; do
    if [ -x "$b" ]; then
      sed -i.bak '/^REMOTION_BROWSER_EXECUTABLE=/d' .env && rm -f .env.bak
      echo "REMOTION_BROWSER_EXECUTABLE=$b" >> .env
      echo "› Tarayıcı: $b"
      break
    fi
  done
fi

echo "› testler"
npm test
echo "› test render"
npm run test:render
