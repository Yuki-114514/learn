#!/bin/bash
set -euo pipefail
TASK_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
TARGET_APP="$HOME/Applications/手写共享.app"
if [ ! -x "$TARGET_APP/Contents/MacOS/HandwritingBridge" ]; then
    /bin/bash "$TASK_DIR/install.sh"
fi
/usr/bin/open "$TARGET_APP"
