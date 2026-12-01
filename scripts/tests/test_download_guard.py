"""Offline unit tests for scripts/download_guard.py (no network access)."""

import io
from pathlib import Path
import sys
import tempfile
import unittest
from urllib.request import Request

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import download_guard as DG  # noqa: E402


class FakeHeaders:
    def __init__(self, content_type="application/pdf"):
        self._ct = content_type

    def get_content_type(self):
        return self._ct


class FakeResponse:
    def __init__(self, body, status=200, content_type="application/pdf"):
        self._buf = io.BytesIO(body)
        self.status = status
        self.headers = FakeHeaders(content_type)

    def read(self, n=-1):
        return self._buf.read(n)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FakeOpener:
    def __init__(self, response):
        self._response = response

    def open(self, url, timeout=45):
        return self._response


class DownloadGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.hosts = ["lms.example.com", "files.example.com"]

    def test_check_url_enforces_https_allowlist_port_and_no_userinfo(self):
        DG.check_url("https://lms.example.com/files/1", self.hosts)
        DG.check_url("https://FILES.EXAMPLE.COM:443/obj/1", self.hosts)
        for bad in (
            "http://lms.example.com/files/1",
            "https://evil.example.org/files/1",
            "https://lms.example.com:8443/files/1",
            "https://user:pass@" + "lms.example.com/files/1",
            "",
        ):
            with self.subTest(url=bad):
                with self.assertRaisesRegex(DG.DownloadError, "download-host-not-allowed"):
                    DG.check_url(bad, self.hosts)

    def test_redirect_handler_blocks_unknown_host_and_strips_auth_cross_host(self):
        handler = DG.AllowedHostRedirect(self.hosts)
        req = Request(
            "https://lms.example.com/api/v1/files/1",
            headers={"Authorization": "Bearer <token>", "Cookie": "session=placeholder", "Accept": "*/*"},
        )
        # Cross-host redirect to another allowlisted host strips Authorization and Cookie.
        redirected = handler.redirect_request(req, None, 302, "Found", {}, "https://files.example.com/signed/obj")
        header_keys = {k.lower() for k in redirected.headers} | {k.lower() for k in redirected.unredirected_hdrs}
        self.assertNotIn("authorization", header_keys)
        self.assertNotIn("cookie", header_keys)
        self.assertIn("accept", header_keys)
        # Same-host redirect keeps headers intact.
        same = handler.redirect_request(req, None, 302, "Found", {}, "https://lms.example.com/files/1/download")
        same_keys = {k.lower() for k in same.headers} | {k.lower() for k in same.unredirected_hdrs}
        self.assertIn("authorization", same_keys)
        # Off-allowlist redirect is rejected.
        with self.assertRaisesRegex(ValueError, "download-host-not-allowed"):
            handler.redirect_request(req, None, 302, "Found", {}, "https://untrusted.example.net/obj")

    def test_download_validates_pdf_magic_html_size_and_preserves_local_edits(self):
        pdf = b"%PDF-1.7\nsynthetic-slide-content\n"
        info = {
            "remote_id": "file-42",
            "title": "Week 1: Intro?.pdf",
            "size": len(pdf),
            "download_url": "https://lms.example.com/files/42",
        }
        got = DG.download_file(info, self.dir, self.hosts, opener=FakeOpener(FakeResponse(pdf)))
        self.assertEqual(got["status"], "downloaded")
        target = Path(got["path"])
        self.assertTrue(target.is_file())
        self.assertEqual(target.read_bytes(), pdf)
        # Repeating identical download reports unchanged.
        again = DG.download_file(info, self.dir, self.hosts, opener=FakeOpener(FakeResponse(pdf)))
        self.assertEqual(again["status"], "unchanged")
        # Local edit (e.g. handwritten annotation) is never overwritten.
        target.write_bytes(pdf + b"% hand-note\n")
        with self.assertRaisesRegex(ValueError, "local-file-changed-preserved"):
            DG.download_file(info, self.dir, self.hosts, opener=FakeOpener(FakeResponse(pdf)))
        self.assertEqual(target.read_bytes(), pdf + b"% hand-note\n")

    def test_rejects_html_login_pages_bad_pdf_size_mismatch_and_unsupported_ext(self):
        # Unsupported extension returns status without opening network.
        res = DG.download_file(
            {"remote_id": "1", "title": "video.mp4", "size": 100, "download_url": "https://lms.example.com/1"},
            self.dir, self.hosts, opener=None,
        )
        self.assertEqual(res["status"], "unsupported-format")
        # text/html response rejected.
        with self.assertRaisesRegex(ValueError, "unexpected-download-response"):
            DG.download_file(
                {"remote_id": "2", "title": "lec.pdf", "size": 10, "download_url": "https://lms.example.com/2"},
                self.dir, self.hosts, opener=FakeOpener(FakeResponse(b"<html>login</html>", content_type="text/html")),
            )
        # Disguised HTML in binary response rejected via content sniff.
        html_body = b"<!DOCTYPE html><html><body>Login</body></html>"
        with self.assertRaisesRegex(ValueError, "unexpected-html-content"):
            DG.download_file(
                {"remote_id": "3", "title": "notes.txt", "size": len(html_body), "download_url": "https://lms.example.com/3"},
                self.dir, self.hosts, opener=FakeOpener(FakeResponse(html_body, content_type="application/octet-stream")),
            )
        # Non-PDF bytes for .pdf rejected.
        with self.assertRaisesRegex(ValueError, "not-a-pdf"):
            DG.download_file(
                {"remote_id": "4", "title": "fake.pdf", "size": 9, "download_url": "https://lms.example.com/4"},
                self.dir, self.hosts, opener=FakeOpener(FakeResponse(b"not-a-pdf")),
            )
        # Size mismatch rejected and leaves no stray temp files.
        with self.assertRaisesRegex(ValueError, "size-mismatch"):
            DG.download_file(
                {"remote_id": "5", "title": "short.pdf", "size": 20, "download_url": "https://lms.example.com/5"},
                self.dir, self.hosts, opener=FakeOpener(FakeResponse(b"%PDF-1.7\n")),
            )
        self.assertEqual(list(self.dir.glob(".dl-*")), [])

    def test_finalize_temp_file_sanitizes_traversal_remote_id(self):
        staged = self.dir / "staged.pdf"
        staged.write_bytes(b"%PDF-1.4\nok\n")
        got = DG.finalize_temp_file(staged, "../../etc/passwd", "Lecture 1.pdf", self.dir)
        self.assertEqual(got["status"], "downloaded")
        placed = Path(got["path"])
        self.assertEqual(placed.parent.resolve(), self.dir.resolve())
        self.assertNotIn("..", placed.name)


if __name__ == "__main__":
    unittest.main()
