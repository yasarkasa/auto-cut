#!/bin/zsh
# Build a self-contained Auto-Cut.app beside this script.
# Usage: ./build.sh [ENVIRONMENT]  (default: the .venv that scripts/setup_app.sh makes in this repository)
#        ./build.sh --release      (downloads Python and the packages for macOS 14, and also makes a disk image)
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(dirname "$here")"
version=0.2.1
packages=lib/python3.12/site-packages
release=""
if [[ "${1:-}" == --release ]]; then
  release=1
  target=14.0
  python_url="https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.12.16%2B20261215-aarch64-apple-darwin-install_only_stripped.tar.gz"
  python_sha256="608715a9847420a9928bdf8d2fb8138b85fdd688880a5f957c25513160597255"
else
  venv="$(cd "${1:-$repo/.venv}" && pwd)" || { echo "Run sh scripts/setup_app.sh first." >&2; exit 1; }
  base="$("$venv/bin/python" -c 'import sys; print(sys.base_prefix)')"
fi
# Build in a new folder, so that a failed build never leaves a half-finished app.
work="$(mktemp -d "$here/.build.XXXXXX")"
trap 'rm -rf "$work"' EXIT
app="$work/Auto-Cut.app"
res="$app/Contents/Resources"
mkdir -p "$app/Contents/MacOS" "$res/editor/results" "$res/python/$packages"

# The interpreter must be relocatable, as in the python-build-standalone releases. The check below verifies it.
if [[ -n "$release" ]]; then
  curl -fL --retry 3 -o "$work/python.tar.gz" "$python_url"
  echo "$python_sha256  $work/python.tar.gz" | shasum -a 256 -c -
  tar -xzf "$work/python.tar.gz" -C "$res"
  pip() {
    "$res/python/bin/python3" -m pip install --isolated --disable-pip-version-check --no-compile --no-deps \
      --only-binary :all: --platform "macosx_${target/./_}_arm64" --target "$@"
  }
  pip "$work/packages" -r "$repo/requirements-de.txt"
  pip "$res/python/asr-packages" -r "$repo/requirements-asr.txt"
  pip "$res/python/train-packages" numpy==2.3.5
  rm -rf "$res/python/$packages"
  mv "$work/packages" "$res/python/$packages"
else
  rsync -a --exclude "$packages" "$base/bin" "$base/lib" "$res/python/"
  rsync -a "$venv/$packages/" "$res/python/$packages/"
  rsync -a "$venv/asr-packages" "$venv/train-packages" "$res/python/"
  mkdir "$res/editor/examples"
  cp "$repo/examples/tipik_ham.wav" "$res/editor/examples/"
fi
# Remove what the editor does not use: build files, Tk and command line scripts with paths of this Mac.
(
  setopt null_glob
  cd "$res/python"
  rm -rf include share lib/pkgconfig lib/{tcl,tk,itcl,thread,libtcl,libtk}* {$packages,asr-packages,train-packages}/bin
  rm -rf lib/python3.12/{test,idlelib,tkinter,turtledemo,ensurepip} "$packages"/{pip,pip-*,torch/include}
  for file in bin/*; do [[ "$file" == bin/python3(|.12) ]] || rm -rf "$file"; done
)
rsync -a --exclude __pycache__ --exclude 'test_*' "$repo/autocut" "$repo/configs" "$repo/scripts" "$res/editor/"
rsync -a "$repo/results/frozen" "$res/editor/results/"
cp "$repo/requirements-asr.txt" "$repo/LICENSE" "$repo/THIRD_PARTY.md" "$res/editor/"
chmod -R a+rX "$res/editor"  # Other users of the Mac must be able to open the app.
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
# Compiled files must not name the build folder. Some packages carry templates that are not valid Python.
find "$res" -name __pycache__ -prune -exec rm -rf {} +
"$res/python/bin/python3" -m compileall -qq -j 0 --invalidation-mode unchecked-hash -s "$res" "$res" || true

# Pip selects wheels for the building Mac, so the packages set the lowest macOS version.
minimum="$(cat "$res"/python/{$packages,asr-packages,train-packages}/*.dist-info/WHEEL |
  sed -nE 's/^Tag:.*macosx_([0-9]+)_([0-9]+)_.*/\1.\2/p' | sort -V | tail -1)"
if [[ -n "$release" && "$minimum" != "$target" ]]; then echo "A package needs macOS $minimum." >&2; exit 1; fi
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
<key>CFBundleIdentifier</key><string>io.github.yasarkasa.auto-cut</string>
<key>CFBundleIconFile</key><string>icon</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>$version</string>
<key>CFBundleVersion</key><string>3</string>
<key>LSMinimumSystemVersion</key><string>$minimum</string>
<key>NSHighResolutionCapable</key><true/>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
</dict></plist>
P
codesign --force --sign - "$app"
codesign --verify --strict "$app"
if [[ -n "$release" ]]; then
  if grep -rlF "$HOME" "$app"; then echo "These files name your home folder." >&2; exit 1; fi
  image="$here/Auto-Cut-$version-arm64.dmg"
  mkdir "$work/image"
  mv "$app" "$work/image/"
  ln -s /Applications "$work/image/Applications"
  install -m 644 "$here/FIRST-START.txt" "$work/image/"
  hdiutil create -quiet -ov -volname Auto-Cut -srcfolder "$work/image" -format ULMO "$image"
  (cd "$here" && shasum -a 256 "${image:t}" | tee "${image:t}.sha256")
  echo "Built $image for macOS $minimum or later ($(du -h "$image" | cut -f1))"
  exit
fi
if [[ -e "$here/Auto-Cut.app" ]]; then mv "$here/Auto-Cut.app" "$work/previous.app"; fi
mv "$app" "$here/Auto-Cut.app"
echo "Built $here/Auto-Cut.app for macOS $minimum or later ($(du -sh "$here/Auto-Cut.app" | cut -f1))"
