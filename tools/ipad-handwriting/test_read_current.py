import importlib.util
import json
import hashlib
from pathlib import Path
import tempfile
import time
import unittest

spec = importlib.util.spec_from_file_location('reader', Path(__file__).with_name('read-current.py'))
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)


class FrameFreshnessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)

    def write(self, mode, timestamp):
        (self.directory / 'status.json').write_text(json.dumps({
            'mode': mode, 'frame_at': timestamp, 'device': 'test', 'sequence': 7, 'session_id': 'test',
            'frame_sha256': hashlib.sha256(b'fixture-frame').hexdigest(),
        }))
        (self.directory / 'latest.png').write_bytes(b'fixture-frame')

    def test_paused_frame_is_never_returned(self):
        self.write('paused', time.time())
        with self.assertRaises(ValueError):
            reader.read_current(self.directory)

    def test_disconnected_frame_is_never_returned(self):
        self.write('waiting', time.time())
        with self.assertRaises(ValueError):
            reader.read_current(self.directory)

    def test_crashed_app_old_frame_is_rejected(self):
        self.write('sharing', time.time() - 60)
        with self.assertRaises(ValueError):
            reader.read_current(self.directory)

    def test_fresh_frame_is_frozen_in_separate_snapshot(self):
        self.write('sharing', time.time())
        result = reader.read_current(self.directory)
        snapshot = Path(result['path'])
        self.addCleanup(snapshot.unlink)
        (self.directory / 'latest.png').write_bytes(b'next-frame')
        self.assertEqual(snapshot.read_bytes(), b'fixture-frame')
        self.assertEqual(result['sequence'], 7)

    def test_image_and_metadata_from_different_frames_are_rejected(self):
        self.write('sharing', time.time())
        (self.directory / 'latest.png').write_bytes(b'next-frame')
        with self.assertRaises(ValueError):
            reader.read_current(self.directory)

    def test_null_frame_at_raises_value_error_not_type_error(self):
        self.write('sharing', None)
        with self.assertRaises(ValueError):
            reader.read_current(self.directory)

    def test_missing_latest_png_retries_and_raises_value_error(self):
        self.write('sharing', time.time())
        (self.directory / 'latest.png').unlink()
        with self.assertRaises(ValueError):
            reader.read_current(self.directory)


if __name__ == '__main__':
    unittest.main()
