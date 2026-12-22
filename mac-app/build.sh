#!/bin/zsh
# Build Auto-Cut.app beside this script. Usage: ./build.sh [PROJECT_FOLDER] (default: the repository this folder is in)
set -eu
cd "$(dirname "$0")"
project="$(cd "${1:-..}" && pwd)"
[[ -x "$project/.venv/bin/python" ]] || { echo "Run sh scripts/setup_app.sh in $project first." >&2; exit 1; }
app=Auto-Cut.app
mkdir -p $app/Contents/MacOS $app/Contents/Resources
swiftc -O -swift-version 5 main.swift -o $app/Contents/MacOS/Auto-Cut -framework Cocoa -framework WebKit
icons="$(mktemp -d)/icon.iconset"; mkdir "$icons"
for s in 16 32 128 256 512; do
  sips -z $s $s icon.png --out "$icons/icon_${s}x$s.png" >/dev/null
  sips -z $((s*2)) $((s*2)) icon.png --out "$icons/icon_${s}x$s@2x.png" >/dev/null
done
iconutil -c icns "$icons" -o $app/Contents/Resources/icon.icns
plist=$app/Contents/Info.plist
cat > $plist <<'P'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Auto-Cut</string>
<key>CFBundleExecutable</key><string>Auto-Cut</string>
<key>CFBundleIdentifier</key><string>local.auto-cut</string>
<key>CFBundleIconFile</key><string>icon</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>0.1</string>
<key>CFBundleVersion</key><string>1</string>
<key>LSMinimumSystemVersion</key><string>13.0</string>
<key>NSHighResolutionCapable</key><true/>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
<key>NSDocumentsFolderUsageDescription</key><string>Auto-Cut runs the editor and models in your project folder.</string>
</dict></plist>
P
plutil -insert AutoCutProject -string "$project" $plist
codesign --force --sign - $app
echo "Built $PWD/$app"
