#!/usr/bin/env bash
# Kokoro-82M (Apache 2.0) yerel TTS kurulumu: Python ortamı + ONNX model dosyaları `.kokoro/` altına.
set -euo pipefail
D="${KOKORO_DIR:-$(dirname "$0")/../.kokoro}"
mkdir -p "$D"
[ -x "$D/venv/bin/python" ] || python3 -m venv "$D/venv"
"$D/venv/bin/pip" install -q -r "$(dirname "$0")/../humanizer/requirements.txt" pytest
U=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
for f in kokoro-v1.0.onnx voices-v1.0.bin; do
  [ -s "$D/$f" ] || curl -sL --retry 4 -o "$D/$f" "$U/$f"
done
echo "Kokoro hazır: $D"
