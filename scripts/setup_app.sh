#!/bin/sh
# Install inside this checkout. No system package manager or external engine.
set -eu
cd "$(dirname "$0")/.."
if [ "$(uname -sm)" != "Darwin arm64" ]; then
    echo "Bu sürüm Apple Silicon üzerinde macOS gerektirir." >&2
    exit 1
fi
if [ ! -x .venv/bin/python ]; then
    python3.12 -m venv .venv
fi
py=.venv/bin/python
"$py" -c 'import sys,platform; assert sys.version_info[:2] == (3,12) and platform.machine() == "arm64", "Python 3.12 arm64 gerekli"'
"$py" -m pip install -r requirements-de.txt
"$py" -m pip install --target .venv/asr-packages --upgrade --no-deps -r requirements-asr.txt
"$py" -m pip install --target .venv/train-packages --upgrade --no-deps numpy==2.3.5
"$py" -m pip check
echo "Kurulum tamamlandı. Podcast Kurgu.command dosyasını çift tıkla."
