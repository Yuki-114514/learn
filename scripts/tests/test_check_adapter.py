"""Offline unit tests for scripts/check_adapter.py."""

import json
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SAMPLE_FIXTURES = ROOT / "scripts/tests/fixtures/adapter_sample"
sys.path.insert(0, str(ROOT / "scripts"))
import check_adapter as CA  # noqa: E402


class CheckAdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_bundled_sample_fixtures_pass_conformance_checker_cli(self):
        proc = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/check_adapter.py"), "--fixture-dir", str(SAMPLE_FIXTURES)],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertTrue(report["ok"])
        self.assertEqual(report["checks"], {"capabilities": True, "courses": True, "materials": True, "assignments": True})

    def test_rejects_forbidden_assignment_privacy_fields_and_signed_persisted_urls(self):
        copy_dir = self.root / "bad_fixtures"
        shutil.copytree(SAMPLE_FIXTURES, copy_dir)
        # Inject forbidden score & description in assignments.json.
        asg = json.loads((copy_dir / "assignments.json").read_text(encoding="utf-8"))
        asg["assignments"][0]["score"] = 99
        asg["assignments"][0]["description"] = "secret"
        (copy_dir / "assignments.json").write_text(json.dumps(asg), encoding="utf-8")
        # Inject signed verifier query into persisted page_url in materials.json.
        mat = json.loads((copy_dir / "materials.json").read_text(encoding="utf-8"))
        mat["files"][0]["page_url"] = "https://lms.example.com/files/1?" + "ver" + "ifier=9f8e7d6c5b4a3210"
        (copy_dir / "materials.json").write_text(json.dumps(mat), encoding="utf-8")

        report = CA.check_fixture_dir(copy_dir)
        self.assertFalse(report["ok"])
        self.assertTrue(any("forbidden assignment privacy field" in e for e in report["errors"]), report["errors"])
        self.assertTrue(any("signed query parameters" in e for e in report["errors"]), report["errors"])

    def test_live_executable_adapter_mode_and_error_channel_expectation(self):
        script = self.root / "fake_adapter.py"
        script.write_text(
            "#!/usr/bin/env python3\n"
            "import json, sys\n"
            "from pathlib import Path\n"
            "cmd = sys.argv[1]\n"
            "if cmd == 'capabilities':\n"
            "    print(json.dumps({'protocol_version': 1, 'adapter': 'fake-lms', 'supports_download_cmd': True, 'channels': ['files', 'discussions']}))\n"
            "elif cmd == 'courses':\n"
            "    print(json.dumps({'courses': [{'remote_id': 'C1', 'name': 'Math', 'term': {'id': 'T1', 'name': 'Fall', 'start_at': '2026-09-01T00:00:00Z', 'end_at': '2027-01-15T23:59:59Z'}}]}))\n"
            "elif cmd == 'materials':\n"
            "    print(json.dumps({'channels': {'files': {'status': 'ok', 'count': 1}, 'discussions': {'status': 'error', 'error': 'HTTP 503'}}, 'files': [{'remote_id': 'F1', 'title': 'L1.pdf', 'size': 12, 'locked': False, 'page_url': 'https://lms.example.com/f/1', 'download_url': None}], 'links': [], 'referenced_file_ids': []}))\n"
            "elif cmd == 'assignments':\n"
            "    print(json.dumps({'assignments': [{'remote_id': 'A1', 'name': 'HW1', 'published': True, 'due_at': '2026-09-20T23:59:00Z', 'lock_at': None, 'submission_state': 'unsubmitted', 'submitted_at': None, 'offline': False, 'url': 'https://lms.example.com/a/1'}]}))\n"
            "elif cmd == 'download':\n"
            "    dest = sys.argv[sys.argv.index('--dest') + 1]\n"
            "    Path(dest).write_bytes(b'%PDF-1.7\\nok\\n')\n"
            "    print(json.dumps({'ok': True, 'size': 12}))\n",
            encoding="utf-8",
        )
        script.chmod(script.stat().st_mode | stat.S_IEXEC)
        cfg = self.root / "platform.json"
        cfg.write_text(json.dumps({
            "schema_version": 1,
            "adapter": "fake-lms",
            "command": [sys.executable, str(script)],
            "allowed_download_hosts": ["lms.example.com"],
        }), encoding="utf-8")
        report = CA.check_live_adapter(
            cfg,
            test_download_ref="F1",
            expect_error_channel="discussions",
            cwd=self.root,
        )
        self.assertTrue(report["ok"], report)
        self.assertTrue(report["checks"]["download"])


if __name__ == "__main__":
    unittest.main()
