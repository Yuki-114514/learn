"""Offline unit tests for scripts/convert_materials.py (all external tools mocked)."""

import json
from pathlib import Path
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


if __name__ == "__main__":
    unittest.main()
