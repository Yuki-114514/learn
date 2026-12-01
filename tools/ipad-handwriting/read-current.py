#!/usr/bin/env python3
"""Return a stable, fresh snapshot for the tutor. Never return a paused/stale frame."""
import json
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import time

DIRECTORY = Path.home() / 'Library/Application Support/HandwritingBridge'


def read_current(directory=DIRECTORY, max_age=5):
    for _ in range(3):
        before = (directory / 'status.json').read_bytes()
        status = json.loads(before)
        frame_at = status.get('frame_at')
        if not isinstance(frame_at, (int, float)) or isinstance(frame_at, bool):
            raise ValueError('当前没有新鲜的共享画面；请开始共享并确认 iPad 已解锁。')
        age = time.time() - frame_at
        if status.get('mode') != 'sharing' or not 0 <= age <= max_age:
            raise ValueError('当前没有新鲜的共享画面；请开始共享并确认 iPad 已解锁。')
        try:
            frame = (directory / 'latest.png').read_bytes()
        except FileNotFoundError:
            continue
        after = (directory / 'status.json').read_bytes()
        if before != after or hashlib.sha256(frame).hexdigest() != status.get('frame_sha256'):
            continue
        # Snapshot is outside the repo; callers can safely view it while sharing updates.
        fd, name = tempfile.mkstemp(prefix='handwriting-', suffix='.png')
        with os.fdopen(fd, 'wb') as handle:
            handle.write(frame)
        return {'path': name, 'device': status.get('device'), 'age_seconds': round(age, 2),
                'session_id': status.get('session_id'), 'sequence': status.get('sequence')}
    raise ValueError('画面正在更新，请重新读取。')


if __name__ == '__main__':
    try:
        print(json.dumps(read_current(), ensure_ascii=False))
    except (OSError, ValueError) as error:
        print(json.dumps({'error': str(error)}, ensure_ascii=False))
        sys.exit(1)
