"""Offline unit tests for scripts/deadlines.py (manual source, offline marks, platform merge)."""

from datetime import date, datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import deadlines as DL  # noqa: E402
import learning_state as LS  # noqa: E402
import materials as M  # noqa: E402
import platform_sync as PS  # noqa: E402


class FakeAdapterClient:
    def __init__(self, responses):
        self.responses = responses

    def assignments(self, course_ref):
        val = self.responses[str(course_ref)]
        if isinstance(val, Exception):
            raise val
        return val


class DeadlinesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "curriculum/course-a").mkdir(parents=True)
        (self.root / "config").mkdir(parents=True)

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/deadlines.py"), "--root", str(self.root), *args],
            capture_output=True, text=True,
        )

    def test_manual_source_in_config_add_done_render_and_panel_integration(self):
        # Zero platform config required for manual path!
        r1 = self.cli("add", "linear-algebra", "--name", "HW1", "--due", "2026-09-20T23:59:00Z")
        self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)
        r2 = self.cli("add", "linear-algebra", "--name", "HW2", "--due", "2026-09-25T23:59:00Z")
        self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
        # Source of truth is in config/deadlines.manual.json (not materials/).
        self.assertTrue((self.root / DL.MANUAL_SOURCE).is_file())
        self.assertFalse((self.root / DL.SNAPSHOT).exists())
        # Render merges into materials/deadlines.json and materials/DEADLINES.md.
        ren = self.cli("render", "--write", "--now", "2026-09-18T10:00:00Z")
        self.assertEqual(ren.returncode, 0, ren.stdout + ren.stderr)
        snap = json.loads((self.root / DL.SNAPSHOT).read_text(encoding="utf-8"))
        self.assertEqual(snap["source"], "manual")
        self.assertEqual([o["name"] for o in snap["owed"]], ["HW1", "HW2"])
        md = (self.root / DL.VIEW).read_text(encoding="utf-8")
        self.assertIn("HW1", md)
        self.assertIn("HW2", md)
        # learning_state.deadline_summary reads the generated snapshot cleanly.
        summary = LS.deadline_summary(self.root, datetime(2026, 9, 18, 10, 0, tzinfo=timezone.utc))
        self.assertTrue(summary["available"])
        self.assertTrue(summary["configured"])
        self.assertEqual(summary["source"], "manual")
        self.assertEqual([u["name"] for u in summary["upcoming"]], ["HW1", "HW2"])
        # Mark HW1 done and re-render.
        done = self.cli("done", "linear-algebra", "m1")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(self.cli("render", "--write", "--now", "2026-09-18T10:00:00Z").returncode, 0)
        snap2 = json.loads((self.root / DL.SNAPSHOT).read_text(encoding="utf-8"))
        self.assertEqual([o["name"] for o in snap2["owed"]], ["HW2"])

    def test_platform_merge_strips_scores_filters_legacy_and_applies_mark_offline(self):
        (self.root / "config/platform.json").write_text(json.dumps({
            "schema_version": 1,
            "adapter": "mock-lms",
            "command": ["python3", "mock.py"],
            "allowed_download_hosts": ["lms.example.com"],
        }), encoding="utf-8")
        manifest = M.new_manifest("course-a", self.root)
        manifest["platform"] = {
            "adapter": "mock-lms",
            "course_id": "C101",
            "term_id": "2026-fall",
            "term_start": "2026-09-01T00:00:00Z",
            "term_end": "2027-01-15T23:59:59Z",
        }
        M.write_json(M.manifest_path(self.root, "course-a"), manifest)
        client = FakeAdapterClient({
            "C101": [
                {
                    "remote_id": "A1",
                    "name": "Lab 1",
                    "published": True,
                    "due_at": "2026-09-20T23:59:00Z",
                    "lock_at": None,
                    "submission_state": "unsubmitted",
                    "submitted_at": None,
                    "offline": False,
                    "score": 98,
                    "comments": "SHOULD_BE_STRIPPED",
                    "description": "PROBLEM_TEXT_STRIPPED",
                },
                {
                    "remote_id": "A2",
                    "name": "Paper Quiz",
                    "published": True,
                    "due_at": "2026-09-21T23:59:00Z",
                    "lock_at": None,
                    "submission_state": "unsubmitted",
                    "submitted_at": None,
                    "offline": False,
                },
                {
                    "remote_id": "A3",
                    "name": "Last Year HW",
                    "published": True,
                    "due_at": "2025-10-01T23:59:00Z",
                    "lock_at": None,
                    "submission_state": "unsubmitted",
                    "submitted_at": None,
                    "offline": False,
                },
                {
                    "remote_id": "A4",
                    "name": "Graded Lab",
                    "published": True,
                    "due_at": "2026-09-19T23:59:00Z",
                    "lock_at": None,
                    "submission_state": "graded",
                    "submitted_at": "2026-09-15T10:00:00Z",
                    "offline": False,
                },
            ]
        })
        now = datetime(2026, 9, 18, 10, 0, tzinfo=timezone.utc)
        res = DL.refresh(self.root, client=client, write=True, on=date(2026, 9, 18), now=now)
        self.assertTrue(res["ok"])
        self.assertTrue(res["written"])
        raw = (self.root / DL.SNAPSHOT).read_text(encoding="utf-8")
        cache_raw = (self.root / DL.PLATFORM_CACHE).read_text(encoding="utf-8")
        for forbidden in ("SHOULD_BE_STRIPPED", "PROBLEM_TEXT_STRIPPED", '"score"'):
            self.assertNotIn(forbidden, raw)
            self.assertNotIn(forbidden, cache_raw)
        snap = json.loads(raw)
        # Only Lab 1 and Paper Quiz are owed (Last Year HW is earlier than term_start; Graded Lab is graded).
        self.assertEqual([o["name"] for o in snap["owed"]], ["Lab 1", "Paper Quiz"])
        self.assertIn("往年遗留", (self.root / DL.VIEW).read_text(encoding="utf-8"))

        # Mark Paper Quiz (remote_id=A2) as submitted offline -> removed from owed on render without network!
        mark = self.cli("mark-offline", "course-a", "A2", "--note", "纸质版已交")
        self.assertEqual(mark.returncode, 0, mark.stdout + mark.stderr)
        ren = self.cli("render", "--write", "--now", "2026-09-18T10:00:00Z")
        self.assertEqual(ren.returncode, 0, ren.stdout + ren.stderr)
        ren_data = json.loads(ren.stdout)
        self.assertEqual(ren_data["marked_offline"], 1)
        self.assertEqual(ren_data["source"], "mock-lms+manual")
        snap_after = json.loads((self.root / DL.SNAPSHOT).read_text(encoding="utf-8"))
        self.assertEqual([o["name"] for o in snap_after["owed"]], ["Lab 1"])
        self.assertIn("标记线下提交：1 项", (self.root / DL.VIEW).read_text(encoding="utf-8"))

        # If every queried course fails later, previous snapshot is preserved untouched.
        prev_snap = (self.root / DL.SNAPSHOT).read_bytes()
        fail_client = FakeAdapterClient({"C101": PS.AdapterError("timeout", transient=True)})
        fail_res = DL.refresh(self.root, client=fail_client, write=True, on=date(2026, 9, 19), now=now)
        self.assertFalse(fail_res["ok"])
        self.assertFalse(fail_res["written"])
        self.assertEqual((self.root / DL.SNAPSHOT).read_bytes(), prev_snap)


if __name__ == "__main__":
    unittest.main()
