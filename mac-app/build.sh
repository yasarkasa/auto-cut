#!/bin/zsh
# Build a self-contained Auto-Cut.app beside this script.
# Usage: ./build.sh [ENVIRONMENT]  (default: the .venv that scripts/setup_app.sh makes in this repository)
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(dirname "$here")"
venv="$(cd "${1:-$repo/.venv}" && pwd)" || { echo "Run sh scripts/setup_app.sh first." >&2; exit 1; }
base="$("$venv/bin/python" -c 'import sys; print(sys.base_prefix)')"
packages=lib/python3.12/site-packages
# Build in a new folder, so that a failed build never leaves a half-finished app.
work="$(mktemp -d "$here/.build.XXXXXX")"
trap 'rm -rf "$work"' EXIT
app="$work/Auto-Cut.app"
res="$app/Contents/Resources"
mkdir -p "$app/Contents/MacOS" "$res/editor/results" "$res/editor/examples" "$res/python/$packages"

# The interpreter must be relocatable, as in the python-build-standalone releases. The check below verifies it.
rsync -a --exclude "$packages" --exclude test --exclude idlelib --exclude tkinter --exclude pkgconfig "$base/bin" "$base/lib" "$res/python/"
rsync -a "$venv/$packages/" "$res/python/$packages/"
rsync -a "$venv/asr-packages" "$venv/train-packages" "$res/python/"
rsync -a --exclude __pycache__ --exclude 'test_*' "$repo/autocut" "$repo/configs" "$repo/scripts" "$res/editor/"
rsync -a "$repo/results/frozen" "$res/editor/results/"
cp "$repo/examples/tipik_ham.wav" "$res/editor/examples/"
cp "$repo/requirements-asr.txt" "$repo/LICENSE" "$repo/THIRD_PARTY.md" "$res/editor/"
env -i HOME="$HOME" "$res/python/bin/python3" -B - "$res/python" <<'P'
import sys
from pathlib import Path
import _ctypes, _ssl, sqlite3, numpy, soundfile, torch
root = Path(sys.argv[1]).resolve()
assert Path(sys.prefix).resolve() == root, "The interpreter is not relocatable."
# Modules without a real file, such as torch.ops, have a relative name there.
files = {m.__name__: Path(m.__file__) for m in list(sys.modules.values()) if getattr(m, "__file__", None)}
outside = [name for name, file in files.items() if file.is_absolute() and root not in file.resolve().parents]
assert not outside, outside
P

# Pip selects wheels for the building Mac, so the packages set the lowest macOS version.
minimum="$(cat "$res"/python/{$packages,asr-packages,train-packages}/*.dist-info/WHEEL |
  sed -nE 's/^Tag:.*macosx_([0-9]+)_([0-9]+)_.*/\1.\2/p' | sort -V | tail -1)"
swiftc -O -swift-version 5 -target "arm64-apple-macos$minimum" "$here/main.swift" \
  -o "$app/Contents/MacOS/Auto-Cut" -framework Cocoa -framework WebKit
icons="$work/icon.iconset"; mkdir "$icons"
for s in 16 32 128 256 512; do
  sips -z $s $s "$here/icon.png" --out "$icons/icon_${s}x$s.png" >/dev/null
  sips -z $((s*2)) $((s*2)) "$here/icon.png" --out "$icons/icon_${s}x$s@2x.png" >/dev/null
done
iconutil -c icns "$icons" -o "$res/icon.icns"
cat > "$app/Contents/Info.plist" <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Auto-Cut</string>
<key>CFBundleExecutable</key><string>Auto-Cut</string>
<key>CFBundleIdentifier</key><string>local.auto-cut</string>
<key>CFBundleIconFile</key><string>icon</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>0.2</string>
<key>CFBundleVersion</key><string>2</string>
<key>LSMinimumSystemVersion</key><string>$minimum</string>
<key>NSHighResolutionCapable</key><true/>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
</dict></plist>
P
codesign --force --sign - "$app"
codesign --verify --strict "$app"
if [[ -e "$here/Auto-Cut.app" ]]; then mv "$here/Auto-Cut.app" "$work/previous.app"; fi
mv "$app" "$here/Auto-Cut.app"
echo "Built $here/Auto-Cut.app for macOS $minimum or later ($(du -sh "$here/Auto-Cut.app" | cut -f1))"
