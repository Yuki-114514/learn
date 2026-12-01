#!/usr/bin/env bash
# Headless daily materials & deadlines pipeline; safe to run unattended or while locked.
# With config/platform.json: platform sync -> deadlines sync -> Office-to-PDF -> STATUS -> check.
# Without config/platform.json (manual-only): manual deadlines render -> Office-to-PDF -> STATUS -> check.
set -u

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_ROOT" || exit 1

PYTHON_BIN="${PYTHON_BIN:-python3}"
sync_status=0
deadlines_status=0

if [ -f "config/platform.json" ]; then
  "$PYTHON_BIN" scripts/platform_sync.py --apply
  sync_status=$?
  [ "$sync_status" -eq 2 ] && exit 2
  "$PYTHON_BIN" scripts/deadlines.py sync --write
  deadlines_status=$?
elif [ -f "config/deadlines.manual.json" ]; then
  "$PYTHON_BIN" scripts/deadlines.py render --write
  deadlines_status=$?
fi

"$PYTHON_BIN" scripts/convert_materials.py
convert_status=$?
[ "$convert_status" -eq 2 ] && exit 2

"$PYTHON_BIN" scripts/materials.py status --write
status_rc=$?

"$PYTHON_BIN" scripts/materials.py check
check_rc=$?

if [ "$sync_status" -ne 0 ]; then
  exit "$sync_status"
fi
if [ "$deadlines_status" -ne 0 ]; then
  exit "$deadlines_status"
fi
if [ "$convert_status" -ne 0 ]; then
  exit "$convert_status"
fi
if [ "$status_rc" -ne 0 ]; then
  exit "$status_rc"
fi
exit "$check_rc"
