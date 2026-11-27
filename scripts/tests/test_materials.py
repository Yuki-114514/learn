"""Unit tests for scripts/materials.py using isolated temporary workspaces."""

from contextlib import redirect_stdout
from datetime import date
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import materials as M  # noqa: E402


DATA = b"%PDF-1.7\nsynthetic-material\n"


class MaterialsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "curriculum").mkdir()

    def make_item(self, **kw):
        base = {
            "id": "canvas-rest:1",
            "title": "lec01.pptx",
            "category": "讲义",
            "status": "active",
            "origin": {"kind": "platform_file", "adapter": "canvas-rest", "remote_id": "1"},
            "path": "materials/course-a/讲义/lec01.pptx",
        }
        return base | kw

    def test_stage_progression_and_retry_abandonment(self):
        self.assertEqual(M.stage(self.make_item(path="")), "download")
        self.assertIsNone(M.stage(self.make_item(path="", download_skipped="too-large")))
        self.assertEqual(M.stage(self.make_item()), "convert")
        self.assertEqual(M.stage(self.make_item(derived={"error": "failed"})), "convert_failed")
        self.assertEqual(
            M.stage(self.make_item(derived={"error": "failed", "attempts": M.CONVERT_ATTEMPTS})),
            "convert_abandoned",
        )
        self.assertIsNone(M.stage(self.make_item(derived={"path": "materials/course-a/_derived/1-lec01.pdf"})))
        self.assertIsNone(M.stage(self.make_item(category="其他")))
        self.assertIsNone(M.stage(self.make_item(no_convert=True)))
        self.assertIsNone(M.stage(self.make_item(status="superseded")))

    def test_validate_rejects_escape_and_invalid_platform_fields(self):
        m = M.new_manifest("course-a", self.root)
        m["platform"] = {"adapter": "canvas-rest", "course_id": ""}
        m["items"] = [
            self.make_item(path="../../etc/passwd"),
            {
                "id": "platform:2",
                "title": "bad-origin",
                "category": "讲义",
                "status": "active",
                "origin": {"kind": "platform_file", "adapter": "canvas-rest"},
            },
            {
                "id": "local:wanted-1",
                "title": "book",
                "category": "教材",
                "status": "wanted",
                "origin": {"kind": "local", "note": "needed"},
                "path": "materials/course-a/教材/book.pdf",
            },
        ]
        errors, _ = M.validate(self.root, "course-a", m)
        self.assertTrue(any("platform.course_id" in e for e in errors), errors)
        self.assertTrue(any("escapes" in e for e in errors), errors)
        self.assertTrue(any("platform_file needs string adapter and remote_id" in e for e in errors), errors)
        self.assertTrue(any("wanted item must not have a path" in e for e in errors), errors)

    def test_check_skips_templates_and_examples_and_detects_duplicate_platform_mapping(self):
        for name in ("templates", "examples"):
            d = self.root / "curriculum" / name
            d.mkdir(parents=True)
            (d / "COURSE.md").write_text("# template\n", encoding="utf-8")
        (self.root / "curriculum" / "course-missing").mkdir()
        (self.root / "curriculum" / "course-missing" / "COURSE.md").write_text("# missing\n", encoding="utf-8")
        platform = {
            "adapter": "canvas-rest",
            "course_id": "101",
            "term_id": "2026-fall",
            "term_start": "2026-09-01T00:00:00Z",
            "term_end": "2027-01-15T23:59:59Z",
        }
        for cid in ("course-a", "course-b"):
            m = M.new_manifest(cid, self.root)
            m["platform"] = dict(platform)
            m["checked_at"] = M.now_iso(self.root)
            M.write_json(M.manifest_path(self.root, cid), m)
        errors, warnings = M.check(self.root)
        self.assertTrue(any("course-b: platform course canvas-rest:101 also mapped by course-a" in e for e in errors), errors)
        self.assertIn("course-missing: no sources.json", warnings)
        self.assertFalse(any("templates" in w or "examples" in w for w in warnings), warnings)

    def test_add_registers_local_file_fulfills_wanted_and_verifies_deep_hash(self):
        M.write_json(M.manifest_path(self.root, "course-a"), M.new_manifest("course-a", self.root))
        wanted = M.want(self.root, "course-a", "Textbook (3e)", "教材", "homework source")
        self.assertEqual([i["status"] for i in M.list_items(self.root, "course-a")["items"]], ["wanted"])
        _, warnings = M.validate(self.root, "course-a", M.read_json(M.manifest_path(self.root, "course-a")))
        self.assertTrue(any("needed but not in the workspace" in w for w in warnings))
        with tempfile.TemporaryDirectory() as outside:
            source = Path(outside) / "book (v3).pdf"
            source.write_bytes(DATA)
            item = M.add(self.root, "course-a", source, "教材", "Textbook (3e)", fulfills=wanted["id"])
            self.assertEqual((item["id"], item["status"]), (wanted["id"], "active"))
            self.assertEqual(item["origin"]["note"], "本地添加资料")
            self.assertEqual((self.root / item["path"]).read_bytes(), DATA)
            self.assertEqual(M.validate(self.root, "course-a", M.read_json(M.manifest_path(self.root, "course-a")), deep=True), ([], []))
            with self.assertRaises(ValueError):
                M.add(self.root, "course-a", source, "教材", "duplicate")
            (self.root / item["path"]).write_bytes(b"%PDF-1.7\ntampered\n")
            errors, _ = M.validate(self.root, "course-a", M.read_json(M.manifest_path(self.root, "course-a")), deep=True)
            self.assertTrue(any("sha256 mismatch" in e for e in errors), errors)

    def test_external_refs_detects_macos_linux_and_tilde_paths_and_respects_exemption(self):
        M.write_json(M.manifest_path(self.root, "course-a"), M.new_manifest("course-a", self.root))
        logs = self.root / "learning-log" / "course-a" / "2026"
        logs.mkdir(parents=True)
        linux_sample = "/" + "home/" + "student/Documents/slides.pdf"
        (logs / "2026-09-10-session.md").write_text(
            "教材 `~/Downloads/notes/textbook.pdf`\n"
            f"讲义 `{linux_sample}`\n"
            "个人草稿 `~/Downloads/draft.pdf`（非资料）\n",
            encoding="utf-8",
        )
        with tempfile.TemporaryDirectory() as home_dir:
            home = Path(home_dir).resolve()
            book = home / "Downloads" / "notes" / "textbook.pdf"
            book.parent.mkdir(parents=True)
            book.write_bytes(DATA)
            with mock.patch.object(M.Path, "home", return_value=home):
                refs = M.list_items(self.root, "course-a")["unregistered"]
                paths = [r["path"] for r in refs]
                self.assertIn("~/Downloads/notes/textbook.pdf", paths)
                self.assertIn(linux_sample, paths)
                self.assertNotIn("~/Downloads/draft.pdf", paths)
                M.add(self.root, "course-a", book, "教材", "Textbook")
                remaining = [r["path"] for r in M.list_items(self.root, "course-a").get("unregistered", [])]
                self.assertNotIn("~/Downloads/notes/textbook.pdf", remaining)
                self.assertIn(linux_sample, remaining)

    def test_timezone_reads_from_state_or_falls_back_to_system_local(self):
        self.assertIsNotNone(M.get_tz(self.root))
        (self.root / "state").mkdir()
        (self.root / "state" / "current.json").write_text(
            json.dumps({"timezone": "America/New_York"}), encoding="utf-8"
        )
        self.assertEqual(M.get_tz(self.root), ZoneInfo("America/New_York"))
        platform = {"term_start": "2026-09-01T00:00:00Z", "term_end": "2026-12-31T23:59:59Z"}
        self.assertTrue(M.term_active(platform, on=date(2026, 9, 15), root=self.root))
        self.assertFalse(M.term_active(platform, on=date(2027, 2, 1), root=self.root))
        (self.root / "state" / "current.json").write_text("{broken", encoding="utf-8")
        self.assertIsNotNone(M.get_tz(self.root))

    def test_cli_status_pending_and_sync_lock_path(self):
        manifest = M.new_manifest("course-a", self.root)
        pptx = self.root / "materials" / "course-a" / "讲义" / "lec01.pptx"
        pptx.parent.mkdir(parents=True)
        pptx.write_bytes(b"pptx")
        manifest["items"] = [
            self.make_item(),
            self.make_item(
                id="canvas-rest:2",
                title="lec02.pptx",
                path="materials/course-a/讲义/lec01.pptx",
                derived={"error": "boom", "attempts": M.CONVERT_ATTEMPTS},
            ),
        ]
        M.write_json(M.manifest_path(self.root, "course-a"), manifest)
        out = io.StringIO()
        with redirect_stdout(out):
            code = M.main(["--root", str(self.root), "status", "--write"])
        self.assertEqual(code, 0)
        status_md = (self.root / "materials" / "STATUS.md").read_text(encoding="utf-8")
        self.assertIn("平台最近检查", status_md)
        self.assertIn("需要人工处理", status_md)
        self.assertIn("lec01.pptx", status_md)
        out = io.StringIO()
        with redirect_stdout(out):
            code = M.main(["--root", str(self.root), "want", "course-a", "--category", "教材", "--title", "Book", "--note", "needed"])
        self.assertEqual(code, 0)
        self.assertTrue((self.root / "materials" / "_sync" / "sync.lock").exists())

    def test_example_manifests_validate_cleanly(self):
        examples = sorted((ROOT / "curriculum" / "examples").glob("*/sources.json"))
        self.assertEqual(
            [p.parent.name for p in examples],
            ["algorithms-princeton", "engineering-workflow", "obsidian", "stanford-cs144"],
        )
        for path in examples:
            cid = path.parent.name
            manifest = M.read_json(path)
            self.assertNotIn("canvas", manifest)
            self.assertNotIn("goodnotes", manifest)
            self.assertEqual(M.validate(ROOT, cid, manifest), ([], []))


if __name__ == "__main__":
    unittest.main()
