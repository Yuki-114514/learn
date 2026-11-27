#!/bin/bash
set -euo pipefail
TASK_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
APP_DIR="$TASK_DIR/build/手写共享.app"
BUNDLE_ID="${HANDWRITING_BUNDLE_ID:-local.learn.handwriting-bridge}"
mkdir -p "$APP_DIR/Contents/MacOS"
/usr/bin/xcrun swiftc -swift-version 5 -target "$(uname -m)-apple-macos14.0" -O \
    -framework AppKit -framework AVFoundation -framework CoreImage -framework CoreMediaIO \
    -framework ImageIO -framework UniformTypeIdentifiers \
    "$TASK_DIR/main.swift" -o "$APP_DIR/Contents/MacOS/HandwritingBridge"
/usr/bin/python3 - "$APP_DIR/Contents/Info.plist" "$BUNDLE_ID" <<'PY'
import plistlib, sys
with open(sys.argv[1], 'wb') as f:
    plistlib.dump({
        'CFBundleExecutable': 'HandwritingBridge',
        'CFBundleIdentifier': sys.argv[2],
        'CFBundleName': '手写共享',
        'CFBundleDisplayName': '手写共享',
        'CFBundleVersion': '1',
        'CFBundleShortVersionString': '1.0',
        'CFBundlePackageType': 'APPL',
        'LSMinimumSystemVersion': '14.0',
        'NSHighResolutionCapable': True,
        'NSCameraUsageDescription': '读取你选择的 iPad 屏幕画面，供本机手写预览和学习检查使用。不会打开 Mac 内置摄像头。',
    }, f, sort_keys=False)
PY
/usr/bin/codesign --force --sign - "$APP_DIR"
printf '%s\n' "$APP_DIR"
