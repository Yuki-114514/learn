"""Offline unit tests for scripts/convert_materials.py (all external tools mocked)."""

import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import convert_materials as CM  # noqa: E402
import materials as M  # noqa: E402


def make_pptx(path, visible=2, hidden=1):
    with zipfile.ZipFile(path, "w") as zf:
        idx = 1
        for _ in range(visible):
            zf.writestr(f"ppt/slides/slide{idx}.xml", "<p:sld><p:cSld/></p:sld>")
            idx += 1
        for _ in range(hidden):
            zf.writestr(f"ppt/slides/slide{idx}.xml", '<p:sld show="0"><p:cSld/></p:sld>')
            idx += 1


class ConvertMaterialsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "curriculum/course-a").mkdir(parents=True)
        pptx_rel = "materials/course-a/讲义/lec01.pptx"
        self.pptx = self.root / pptx_rel
        self.pptx.parent.mkdir(parents=True)
        make_pptx(self.pptx, visible=2, hidden=1)
        manifest = M.new_manifest("course-a", self.root)
        manifest["items"] = [
            {
                "id": "mock:1",
                "title": "lec01.pptx",
                "category": "讲义",
                "status": "active",
                "origin": {"kind": "platform_file", "adapter": "mock", "remote_id": "1"},
                "path": pptx_rel,
                "sha256": M.sha256(self.pptx),
                "size": self.pptx.stat().st_size,
            }
        ]
        M.write_json(M.manifest_path(self.root, "course-a"), manifest)

    def test_visible_slides_counts_only_non_hidden_slides(self):
        self.assertEqual(CM.visible_slides(self.pptx), 2)

    def test_auto_without_office_skips_with_opt_in_note_and_none_skips(self):
        with mock.patch.object(CM, "has_macos_office", return_value=False):
            res = CM.run(self.root)
            self.assertEqual(res["backend"], "unconfigured")
            self.assertEqual(res["results"], [])
            self.assertIn("libreoffice", res["note"])
        res_none = CM.run(self.root, backend="none")
        self.assertEqual(res_none["backend"], "none")
        self.assertEqual(res_none["results"], [])

    def test_libreoffice_happy_path_verifies_pages_non_blank_and_adds_caveat(self):
        def fake_export(src, dst):
            dst.write_bytes(b"%PDF-1.7\nconverted-pdf\n")
            return "libreoffice"

        with mock.patch.object(CM, "export_libreoffice", side_effect=fake_export), \
                mock.patch.object(CM, "pdf_pages", return_value=2), \
                mock.patch.object(CM, "page_not_blank", return_value=True):
            res = CM.run(self.root, backend="libreoffice")
        self.assertEqual(len(res["results"]), 1)
        self.assertEqual(res["results"][0]["status"], "converted")
        self.assertEqual(res["results"][0]["pages"], 2)
        self.assertIn("SmartArt", res["results"][0]["warning"])
        saved = M.read_json(M.manifest_path(self.root, "course-a"))
        derived = saved["items"][0]["derived"]
        self.assertEqual(derived["method"], "libreoffice")
        self.assertTrue((self.root / derived["path"]).is_file())
        self.assertEqual(M.validate(self.root, "course-a", saved, deep=True), ([], []))

    def test_page_mismatch_and_blank_page_fail_and_abandon_after_three_attempts(self):
        def fake_export(src, dst):
            dst.write_bytes(b"%PDF-1.7\nshort\n")
            return "powerpoint"

        with mock.patch.object(CM, "export_macos_office", side_effect=fake_export), \
                mock.patch.object(CM, "pdf_pages", return_value=3), \
                mock.patch.object(CM, "page_not_blank", return_value=True):
            r1 = CM.run(self.root, backend="macos-office")
            self.assertEqual(r1["results"][0]["status"], "failed")
            self.assertIn("page-count 3 != visible slides 2", r1["results"][0]["error"])

        with mock.patch.object(CM, "export_macos_office", side_effect=fake_export), \
                mock.patch.object(CM, "pdf_pages", return_value=2), \
                mock.patch.object(CM, "page_not_blank", return_value=False):
            r2 = CM.run(self.root, backend="macos-office")
            self.assertEqual(r2["results"][0]["attempts"], 2)
            self.assertIn("blank-page-sample", r2["results"][0]["error"])
            r3 = CM.run(self.root, backend="macos-office")
            self.assertEqual(r3["results"][0]["attempts"], 3)

        # After 3 attempts, stage becomes convert_abandoned so a 4th run does not retry.
        saved = M.read_json(M.manifest_path(self.root, "course-a"))
        self.assertEqual(M.stage(saved["items"][0]), "convert_abandoned")
        r4 = CM.run(self.root, backend="macos-office")
        self.assertEqual(r4["results"], [])

    def test_macos_staging_timeout_and_word_active_document_guard(self):
        docx = self.root / "materials/course-a/讲义/notes.docx"
        docx.write_bytes(b"PK\x03\x04fake-docx")
        fake_home = self.root / "fake-home"
        fake_home.mkdir()
        # Staging timeout raises a clean staging-timeout ValueError without running osascript.
        with mock.patch.object(Path, "home", return_value=fake_home), \
                mock.patch.object(CM.subprocess, "run", side_effect=subprocess.TimeoutExpired(["cp"], 30)) as run_mock:
            with self.assertRaisesRegex(ValueError, "staging-timeout"):
                CM.export_macos_office(docx, self.root / "out.pdf")
            self.assertEqual(run_mock.call_count, 1)
            self.assertEqual(run_mock.call_args.args[0][0], "cp")

        # Word AppleScript receives staged filename/stem and active-document-mismatch guard.
        captured = []

        def fake_subproc(cmd, **kwargs):
            captured.append(cmd)
            if cmd[0] == "cp":
                Path(cmd[3]).write_bytes(b"PK\x03\x04fake-docx")
                return subprocess.CompletedProcess(cmd, 0, "", "")
            if cmd[0] == "osascript":
                work_dir = fake_home / "Library/Containers/com.microsoft.Word/Data/tmp-convert"
                (work_dir / "out.pdf").write_bytes(b"%PDF-1.7\nword\n")
                return subprocess.CompletedProcess(cmd, 0, "", "")
            raise AssertionError(f"unexpected command: {cmd}")

        out_pdf = self.root / "word-out.pdf"
        with mock.patch.object(Path, "home", return_value=fake_home), \
                mock.patch.object(CM.subprocess, "run", side_effect=fake_subproc):
            method = CM.export_macos_office(docx, out_pdf)
        self.assertEqual(method, "word")
        self.assertTrue(out_pdf.is_file())
        osa_script = captured[1][2]
        self.assertIn("active-document-mismatch", osa_script)
        self.assertIn('"in.docx"', osa_script)
        self.assertIn('"in"', osa_script)

    def test_conversion_rereads_manifest_under_sync_lock_preserving_concurrent_updates(self):
        manifest_path = M.manifest_path(self.root, "course-a")

        def fake_export(src, dst):
            # Simulate a concurrent `materials.py want` updating sources.json during conversion.
            concurrent = M.read_json(manifest_path)
            concurrent["items"].append({
                "id": "local:wanted-concurrent",
                "title": "Textbook",
                "category": "教材",
                "status": "wanted",
                "origin": {"kind": "local", "note": "added while converting"},
            })
            M.write_json(manifest_path, concurrent)
            dst.write_bytes(b"%PDF-1.7\nconverted\n")
            return "libreoffice"

        with mock.patch.object(CM, "export_libreoffice", side_effect=fake_export), \
                mock.patch.object(CM, "pdf_pages", return_value=2), \
                mock.patch.object(CM, "page_not_blank", return_value=True):
            res = CM.run(self.root, backend="libreoffice")
        self.assertEqual(res["results"][0]["status"], "converted")
        final = M.read_json(manifest_path)
        ids = {i["id"] for i in final["items"]}
        self.assertEqual(ids, {"mock:1", "local:wanted-concurrent"})
        self.assertTrue(final["items"][0]["derived"]["path"].endswith(".pdf"))

    def test_concurrent_convert_lock_returns_exit_code_2_and_nightly_sync_stops_on_2(self):
        with M.convert_lock(self.root, blocking=False):
            proc = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts/convert_materials.py"),
                 "--root", str(self.root), "--backend", "none"],
                capture_output=True, text=True,
            )
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertFalse(payload["ok"])
        self.assertIn("another conversion is running", payload["error"])

        # Verify nightly-sync.sh aborts immediately with exit code 2 on sync or convert lock conflict.
        sandbox = self.root / "nightly-sandbox"
        (sandbox / "scripts").mkdir(parents=True)
        (sandbox / "config").mkdir(parents=True)
        (sandbox / "config/platform.json").write_text("{}", encoding="utf-8")
        nightly = sandbox / "scripts/nightly-sync.sh"
        nightly.write_text((ROOT / "scripts/nightly-sync.sh").read_text(encoding="utf-8"), encoding="utf-8")
        nightly.chmod(nightly.stat().st_mode | stat.S_IEXEC)

        for conflict_script, expected_calls in (
            ("scripts/platform_sync.py", ["scripts/platform_sync.py"]),
            ("scripts/convert_materials.py", [
                "scripts/platform_sync.py", "scripts/deadlines.py", "scripts/convert_materials.py"
            ]),
        ):
            with self.subTest(conflict=conflict_script):
                log = sandbox / "calls.log"
                log.unlink(missing_ok=True)
                fake_py = sandbox / "fake_python.sh"
                fake_py.write_text(
                    f'#!/usr/bin/env bash\n'
                    f'echo "$1" >> "{log}"\n'
                    f'if [ "$1" = "{conflict_script}" ]; then exit 2; fi\n'
                    f'exit 0\n',
                    encoding="utf-8",
                )
                fake_py.chmod(fake_py.stat().st_mode | stat.S_IEXEC)
                env = dict(os.environ, PYTHON_BIN=str(fake_py))
                res = subprocess.run(["/bin/bash", str(nightly)], env=env, capture_output=True, text=True)
                self.assertEqual(res.returncode, 2, res.stdout + res.stderr)
                self.assertEqual(log.read_text(encoding="utf-8").splitlines(), expected_calls)


if __name__ == "__main__":
    unittest.main()
