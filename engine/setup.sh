#!/usr/bin/env bash
# Prepares a fresh workspace. Run from the repo root: bash engine/setup.sh   (takes ~8-10 min the first time)
set -e
pip install --break-system-packages -q kokoro-onnx soundfile opencv-python-headless pillow numpy onnxruntime edge-tts >/dev/null 2>&1 || true
mkdir -p /home/claude/tts /home/claude/depth /home/claude/voice
cd /home/claude/tts
[ -s kokoro-v1.0.onnx ] || curl -sfL -o kokoro-v1.0.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
[ -s voices.bin ] || curl -sfL -o voices.bin https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
[ -s /home/claude/depth/midas_small.onnx ] || curl -sfL -o /home/claude/depth/midas_small.onnx https://github.com/isl-org/MiDaS/releases/download/v2_1/model-small.onnx
# voice clone (Chatterbox multilingual, MIT) + whisper for word timings, in their own venv
if [ ! -x /home/claude/vc/bin/python ]; then
  python3 -m venv /home/claude/vc
  /home/claude/vc/bin/pip install -q --upgrade pip >/dev/null 2>&1
  /home/claude/vc/bin/pip install -q chatterbox-tts faster-whisper soundfile "setuptools<81" >/dev/null 2>&1
fi
echo "setup ok"
