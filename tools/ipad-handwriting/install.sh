#!/bin/bash
set -euo pipefail
TASK_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
SOURCE_APP="$TASK_DIR/build/手写共享.app"
TARGET_APP="$HOME/Applications/手写共享.app"
BUNDLE_ID="${HANDWRITING_BUNDLE_ID:-local.learn.handwriting-bridge}"
if [ ! -x "$SOURCE_APP/Contents/MacOS/HandwritingBridge" ]; then
    /bin/bash "$TASK_DIR/build.sh"
fi
mkdir -p "$HOME/Applications"
if [ -e "$TARGET_APP" ]; then
    # Upgrade: quit the running copy and keep the old version next to the build output.
    /usr/bin/osascript -e 'on run argv' -e 'quit app id (item 1 of argv)' -e 'end run' "$BUNDLE_ID" >/dev/null 2>&1 \
        || /usr/bin/pkill -x HandwritingBridge || true
    for _ in 1 2 3 4 5 6 7 8 9 10; do /usr/bin/pgrep -x HandwritingBridge >/dev/null || break; sleep 0.5; done
    /bin/mv "$TARGET_APP" "$TASK_DIR/build/previous-installed-$(date +%Y%m%d-%H%M%S).app"
fi
/usr/bin/ditto "$SOURCE_APP" "$TARGET_APP"
printf '%s\n' "$TARGET_APP"
