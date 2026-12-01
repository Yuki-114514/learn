"""Offline unit tests for scripts/platform_sync.py using a synthetic CLI mock adapter."""

from datetime import date
import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import materials as M  # noqa: E402
import platform_sync as PS  # noqa: E402


MOCK_ADAPTER_SCRIPT = '''#!/usr/bin/env python3
import argparse
import json
from pathlib import Path
import sys

p = argparse.ArgumentParser()
p.add_argument("cmd")
p.add_argument("--config")
p.add_argument("--course-ref")
p.add_argument("--file-ref")
p.add_argument("--dest")
p.add_argument("--ignore-channel", action="append", default=[])
args = p.parse_args()

cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
state = json.loads(Path(cfg["mock_state"]).read_text(encoding="utf-8"))

if args.cmd == "capabilities":
    print(json.dumps({
        "protocol_version": 1,
        "adapter": "mock-lms",
        "supports_download_cmd": True,
        "channels": ["files", "modules"],
    }))
elif args.cmd == "courses":
    print(json.dumps({"courses": state["courses"]}))
elif args.cmd == "materials":
    payload = state["materials"][args.course_ref]
    print(json.dumps(payload))
elif args.cmd == "download":
    content = state["blobs"][args.file_ref].encode("utf-8")
    Path(args.dest).write_bytes(content)
    print(json.dumps({"ok": True, "size": len(content)}))
else:
    print(json.dumps({"error": f"unknown cmd {args.cmd}", "transient": False}))
    sys.exit(1)
'''


class PlatformSyncTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "curriculum/course-a").mkdir(parents=True)
        (self.root / "config").mkdir(parents=True)
        self.adapter = self.root / "config/mock_adapter.py"
        self.adapter.write_text(MOCK_ADAPTER_SCRIPT, encoding="utf-8")
        self.adapter.chmod(self.adapter.stat().st_mode | stat.S_IEXEC)
        self.mock_state_path = self.root / "mock_state.json"
        self.config_path = self.root / "config/platform.json"
        self.config_path.write_text(json.dumps({
            "schema_version": 1,
            "adapter": "mock-lms",
            "command": [sys.executable, str(self.adapter)],
            "allowed_download_hosts": ["lms.example.com"],
            "mock_state": str(self.mock_state_path),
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

    def write_mock(self, state):
        self.mock_state_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/platform_sync.py"), "--root", str(self.root), *args],
            capture_output=True, text=True,
        )

    def test_dry_run_then_apply_downloads_verifies_dedups_and_strips_signed_urls(self):
        pdf1 = "%PDF-1.7\nlecture-one-body\n"
        signed_query = "ver" + "ifier=9f8e7d6c5b4a3210fedcba"
        self.write_mock({
            "courses": [
                {
                    "remote_id": "C101",
                    "name": "Linear Algebra",
                    "term": {
                        "id": "2026-fall",
                        "name": "Fall 2026",
                        "start_at": "2026-09-01T00:00:00Z",
                        "end_at": "2027-01-15T23:59:59Z",
                    },
                },
                {
                    "remote_id": "C202",
                    "name": "Unregistered Course",
                    "term": {
                        "id": "2026-fall",
                        "name": "Fall 2026",
                        "start_at": "2026-09-01T00:00:00Z",
                        "end_at": "2027-01-15T23:59:59Z",
                    },
                },
            ],
            "materials": {
                "C101": {
                    "channels": {
                        "files": {"status": "ok", "count": 2},
                        "modules": {"status": "ok", "count": 1},
                    },
                    "files": [
                        {
                            "remote_id": "10",
                            "title": "Week1 Lecture.pdf",
                            "size": len(pdf1),
                            "folder": "course files/slides",
                            "locked": False,
                            "page_url": "https://lms.example.com/courses/C101/files/10",
                            "download_url": None,
                        },
                        {
                            "remote_id": "11",
                            "title": "Week1 Lecture Copy.pdf",
                            "size": len(pdf1),
                            "folder": "course files/slides",
                            "locked": False,
                            "page_url": f"https://lms.example.com/courses/C101/files/11?{signed_query}",
                            "download_url": None,
                        },
                    ],
                    "links": [
                        {"remote_id": "L1", "title": "Course Site", "url": "https://cs.example.com/la"}
                    ],
                    "referenced_file_ids": ["999"],
                }
            },
            "blobs": {"10": pdf1, "11": pdf1},
        })
        # Dry run reports new items & unregistered course without writing sources.json.
        dry = self.cli("--on", "2026-09-15")
        self.assertEqual(dry.returncode, 0, dry.stdout + dry.stderr)
        dry_data = json.loads(dry.stdout)
        self.assertEqual(dry_data["unregistered"], [{"remote_id": "C202", "name": "Unregistered Course"}])
        self.assertEqual(dry_data["courses"]["course-a"]["referenced_unlisted"], ["999"])
        self.assertEqual(M.read_json(M.manifest_path(self.root, "course-a"))["items"], [])

        # Apply downloads via adapter download command, deduplicates SHA-256, and writes clean sources.json.
        applied = self.cli("--apply", "--on", "2026-09-15")
        self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
        raw_manifest = M.manifest_path(self.root, "course-a").read_text(encoding="utf-8")
        self.assertNotIn(signed_query, raw_manifest)
        self.assertNotIn("_download_url", raw_manifest)
        saved = json.loads(raw_manifest)
        self.assertEqual(M.validate(self.root, "course-a", saved, deep=True), ([], []))
        by_id = {i["id"]: i for i in saved["items"]}
        self.assertEqual(by_id["mock-lms:10"]["category"], "讲义")
        self.assertTrue(by_id["mock-lms:11"].get("no_convert"))
        self.assertIn("sha256 一致", by_id["mock-lms:11"]["note"])
        self.assertTrue(list((self.root / "materials/_sync/log").glob("*.json")))

    def test_channel_error_isolation_replacement_and_history_on_size_change(self):
        manifest = M.read_json(M.manifest_path(self.root, "course-a"))
        course = {
            "remote_id": "C101",
            "name": "Course A",
            "term": {"id": "T1", "name": "Fall", "start_at": "2026-09-01T00:00:00Z", "end_at": "2027-01-15T23:59:59Z"},
        }
        # Seed one existing downloaded active item.
        manifest["items"].append({
            "id": "mock-lms:100",
            "title": "HW1.pdf",
            "category": "作业",
            "status": "active",
            "origin": {"kind": "platform_file", "adapter": "mock-lms", "remote_id": "100"},
            "path": "materials/course-a/作业/100-old.pdf",
            "sha256": "aaa",
            "size": 100,
        })
        # When files channel fails, existing active item MUST NOT become missing_remote.
        err_report = PS.merge(
            manifest, "mock-lms", course,
            {"channels": {"files": {"status": "error", "error": "timeout"}}, "files": [], "links": [], "referenced_file_ids": []},
            on="2026-09-16", root=self.root,
        )
        self.assertEqual(err_report["missing_remote"], [])
        self.assertEqual(manifest["items"][0]["status"], "active")
        # Same remote_id with new size moves old snapshot to history[] and clears path for re-download.
        chg_report = PS.merge(
            manifest, "mock-lms", course,
            {"channels": {"files": {"status": "ok", "count": 1}},
             "files": [{"remote_id": "100", "title": "HW1.pdf", "size": 250, "folder": "", "locked": False}],
             "links": [], "referenced_file_ids": []},
            on="2026-09-17", root=self.root,
        )
        self.assertIn("mock-lms:100", chg_report["changed"])
        self.assertEqual(len(manifest["items"][0]["history"]), 1)
        self.assertNotIn("path", manifest["items"][0])
        # Vanished item replaced by same-title new upload becomes superseded with superseded_by/replaces links.
        rep_report = PS.merge(
            manifest, "mock-lms", course,
            {"channels": {"files": {"status": "ok", "count": 1}},
             "files": [{"remote_id": "101", "title": "HW1.pdf", "size": 260, "folder": "", "locked": False}],
             "links": [], "referenced_file_ids": []},
            on="2026-09-18", root=self.root,
        )
        self.assertIn("mock-lms:100", rep_report["missing_remote"])
        by_id = {i["id"]: i for i in manifest["items"]}
        self.assertEqual(by_id["mock-lms:100"]["status"], "superseded")
        self.assertEqual(by_id["mock-lms:100"]["superseded_by"], "mock-lms:101")
        self.assertEqual(by_id["mock-lms:101"]["replaces"], "mock-lms:100")

    def test_supersede_new_ids_below_numeric_only_rule_and_date_rule_and_overlapping_terms(self):
        # Overlapping active terms are rejected instead of guessing.
        with self.assertRaisesRegex(ValueError, "overlapping active terms"):
            PS.current_term_courses([
                {"remote_id": "1", "term": {"id": "T1", "start_at": "2026-09-01T00:00:00Z", "end_at": "2026-12-31T23:59:59Z"}},
                {"remote_id": "2", "term": {"id": "T2", "start_at": "2026-09-01T00:00:00Z", "end_at": "2026-12-31T23:59:59Z"}},
            ], date(2026, 10, 1), root=self.root)
        # Numeric comparison works numerically ("9" < "10", NOT lexicographical "9" > "10").
        manifest = M.new_manifest("course-a", self.root)
        manifest["policy"] = {"supersede_new_ids_below": "10", "supersede_before_date": "2026-09-01"}
        course = {
            "remote_id": "C101", "name": "A",
            "term": {"id": "T1", "name": "Fall", "start_at": "2026-09-01T00:00:00Z", "end_at": "2027-01-15T23:59:59Z"},
        }
        rep = PS.merge(
            manifest, "mock-lms", course,
            {
                "channels": {"files": {"status": "ok", "count": 4}},
                "files": [
                    {"remote_id": "9", "title": "old_num.pdf", "size": 10, "locked": False},
                    {"remote_id": "10", "title": "new_num.pdf", "size": 10, "locked": False},
                    {"remote_id": "uuid-abc", "title": "non_num.pdf", "size": 10, "locked": False},
                    {"remote_id": "20", "title": "old_date.pdf", "size": 10, "locked": False, "updated_at": "2025-05-01T00:00:00Z"},
                ],
                "links": [],
                "referenced_file_ids": [],
            },
            on="2026-09-15", root=self.root,
        )
        by_id = {i["id"]: i for i in manifest["items"]}
        self.assertEqual(by_id["mock-lms:9"]["status"], "superseded")
        self.assertEqual(by_id["mock-lms:10"]["status"], "active")
        # Non-numeric remote_id skips supersede_new_ids_below and emits a warning!
        self.assertEqual(by_id["mock-lms:uuid-abc"]["status"], "active")
        self.assertTrue(any("non-numeric remote_id" in w for w in rep["warnings"]), rep["warnings"])
        # supersede_before_date marks items updated before cutoff as superseded.
        self.assertEqual(by_id["mock-lms:20"]["status"], "superseded")

    def test_concurrent_sync_lock_returns_exit_code_2(self):
        # Holding sync_lock must cause a second non-blocking platform_sync run to fail fast with exit code 2.
        with M.sync_lock(self.root):
            with self.assertRaises(BlockingIOError):
                with M.sync_lock(self.root, blocking=False):
                    pass
            proc = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts/platform_sync.py"), "--root", str(self.root)],
                capture_output=True,
                text=True,
            )
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertFalse(payload["ok"])
        self.assertIn("another sync is running", payload["error"])

    def test_partial_file_channel_errors_prevent_false_missing_remote(self):
        course = {
            "remote_id": "C101",
            "name": "Course A",
            "term": {"id": "T1", "name": "Fall", "start_at": "2026-09-01T00:00:00Z", "end_at": "2027-01-15T23:59:59Z"},
        }
        for failing_channels in (
            {"files": {"status": "ok", "count": 0}, "folders": {"status": "error", "error": "timeout"}},
            {"files": {"status": "ok", "count": 0}, "discussion_topics": {"status": "error", "error": "502"}},
            {"files": {"status": "ok", "count": 0}, "folders": {"status": "ok", "count": 1},
             "folder:42": {"status": "error", "error": "500"}},
        ):
            with self.subTest(channels=list(failing_channels)):
                manifest = M.new_manifest("course-a", self.root)
                manifest["items"].append({
                    "id": "mock-lms:100", "title": "HW1.pdf", "category": "作业", "status": "active",
                    "origin": {"kind": "platform_file", "adapter": "mock-lms", "remote_id": "100"},
                })
                rep = PS.merge(
                    manifest, "mock-lms", course,
                    {"channels": failing_channels, "files": [], "links": [], "referenced_file_ids": []},
                    on="2026-09-16", root=self.root,
                )
                self.assertEqual(rep["missing_remote"], [])
                self.assertEqual(manifest["items"][0]["status"], "active")
        # A restricted folder (401/403 hidden by instructor) is steady state and still allows missing_remote.
        manifest = M.new_manifest("course-a", self.root)
        manifest["items"].append({
            "id": "mock-lms:100", "title": "HW1.pdf", "category": "作业", "status": "active",
            "origin": {"kind": "platform_file", "adapter": "mock-lms", "remote_id": "100"},
        })
        rep = PS.merge(
            manifest, "mock-lms", course,
            {"channels": {"files": {"status": "ok", "count": 0}, "folders": {"status": "ok", "count": 1},
                          "folder:42": {"status": "restricted", "error": "HTTP 403"}},
             "files": [], "links": [], "referenced_file_ids": []},
            on="2026-09-16", root=self.root,
        )
        self.assertEqual(rep["missing_remote"], ["mock-lms:100"])
        self.assertEqual(manifest["items"][0]["status"], "missing_remote")

    def test_fetch_pending_preserves_typed_download_error_and_redacts_unexpected_errors(self):
        class StubOpener:
            def open(self, url, timeout=45):
                raise RuntimeError(f"connection reset on {url}")

        manifest = M.new_manifest("course-a", self.root)
        manifest["platform"] = {
            "adapter": "mock-lms", "course_id": "C101", "term_id": "T1",
            "term_start": "2026-09-01T00:00:00Z", "term_end": "2027-01-15T23:59:59Z",
        }
        secret_token = "ver" + "ifier=supersecret987654321"
        manifest["items"] = [
            {
                "id": "mock-lms:bad-host", "title": "slides.pdf", "category": "讲义", "status": "active",
                "origin": {"kind": "platform_file", "adapter": "mock-lms", "remote_id": "bad-host"},
                "remote": {"size": 100},
                "_download_url": f"https://evil.example.net/file?{secret_token}",
            },
            {
                "id": "mock-lms:net-err", "title": "hw.pdf", "category": "作业", "status": "active",
                "origin": {"kind": "platform_file", "adapter": "mock-lms", "remote_id": "net-err"},
                "remote": {"size": 100},
                "_download_url": f"https://lms.example.com/file?{secret_token}",
            },
        ]
        results = PS.fetch_pending(
            self.root, "course-a", manifest, client=None,
            allowed_hosts=["lms.example.com"], supports_download_cmd=False, opener=StubOpener(),
        )
        self.assertEqual(results, [
            ("mock-lms:bad-host", "failed:download-host-not-allowed"),
            ("mock-lms:net-err", "failed:RuntimeError"),
        ])
        self.assertNotIn(secret_token, json.dumps(results))


if __name__ == "__main__":
    unittest.main()
