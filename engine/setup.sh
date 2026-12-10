#!/usr/bin/env bash
# Prepares a fresh workspace to produce videos. Run from the repo root: bash engine/setup.sh
set -e
pip install --break-system-packages -q kokoro-onnx soundfile opencv-python-headless pillow numpy >/dev/null 2>&1 || true
mkdir -p /home/claude/tts
cd /home/claude/tts
[ -s kokoro-v1.0.onnx ] || curl -sfL -o kokoro-v1.0.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
[ -s voices.bin ] || curl -sfL -o voices.bin https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
which ffmpeg >/dev/null && echo "setup ok"
