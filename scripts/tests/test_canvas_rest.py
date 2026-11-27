"""Offline unit tests for scripts/adapters/canvas_rest.py using synthetic HTTP responses."""

import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/adapters"))
import canvas_rest as CR  # noqa: E402


class FakeHeaders(dict):
    def __init__(self, values=None, content_type="application/json"):
        super().__init__(values or {})
        self._ct = content_type

    def get(self, key, default=None):
        for k, v in self.items():
            if k.lower() == key.lower():
                return v
        return default

    def get_content_type(self):
        return self._ct


class FakeResponse:
    def __init__(self, body, status=200, headers=None, content_type="application/json"):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self._buf = io.BytesIO(raw)
        self.status = status
        self.headers = FakeHeaders(headers, content_type=content_type)

    def read(self, n=-1):
        return self._buf.read(n)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FakeOpener:
    def __init__(self, routes):
        self.routes = routes
        self.seen_requests = []

    def open(self, req, timeout=45):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        self.seen_requests.append((url, dict(req.header_items()) if hasattr(req, "header_items") else {}))
        val = self.routes[url]
        if callable(val):
            val = val()
        if isinstance(val, Exception):
            raise val
        return val


class CanvasRestAdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.cfg = {
            "base_url": "https://lms.example.com",
            "base_host": "lms.example.com",
            "token_env": "CANVAS_API_TOKEN",
            "allowed_download_hosts": ["lms.example.com", "files.example.com"],
        }
        self.fake_tok = "synthetic-" + "placeholder-token"

    def test_capabilities_and_courses_pagination(self):
        caps = CR.cmd_capabilities()
        self.assertEqual(caps["protocol_version"], 1)
        self.assertEqual(caps["adapter"], "canvas-rest")
        self.assertTrue(caps["supports_download_cmd"])

        page1 = "https://lms.example.com/api/v1/courses?include[]=term&per_page=100"
        page2 = "https://lms.example.com/api/v1/courses?page=2&per_page=100"
        opener = FakeOpener({
            page1: FakeResponse(
                [{"id": 101, "name": "Course 1", "term": {"id": 9, "name": "Fall", "start_at": "2026-09-01T00:00:00Z", "end_at": "2027-01-15T23:59:59Z"}}],
                headers={"Link": f'<{page2}>; rel="next"'},
            ),
            page2: FakeResponse(
                [{"id": 102, "name": "Course 2", "term": {"id": 9, "name": "Fall", "start_at": "2026-09-01T00:00:00Z", "end_at": "2027-01-15T23:59:59Z"}}],
            ),
        })
        client = CR.CanvasRestClient(self.cfg, self.fake_tok, opener=opener)
        res = CR.cmd_courses(client)
        self.assertEqual([c["remote_id"] for c in res["courses"]], ["101", "102"])
        self.assertEqual(res["courses"][0]["term"]["id"], "9")

    def test_materials_channel_isolation_hidden_folders_and_restricted_401(self):
        base = "https://lms.example.com/api/v1"
        opener = FakeOpener({
            f"{base}/courses/101/files?per_page=100": FakeResponse([
                {"id": 1, "display_name": "Lec1.pdf", "size": 120, "folder_id": 10, "locked": False, "url": "https://files.example.com/signed"},
            ]),
            f"{base}/courses/101/folders?per_page=100": FakeResponse([
                {"id": 10, "full_name": "course files/slides", "files_count": 2},
                {"id": 11, "full_name": "course files/hidden", "files_count": 1},
            ]),
            f"{base}/folders/10/files?per_page=100": FakeResponse([
                {"id": 2, "display_name": "Lec2.pdf", "size": 240, "folder_id": 10, "locked": False},
            ]),
            f"{base}/folders/11/files?per_page=100": lambda: HTTPError(f"{base}/folders/11/files", 401, "Unauthorized", {}, io.BytesIO(b"")),
            f"{base}/courses/101/modules?include[]=items&per_page=100": FakeResponse([
                {"id": 1, "items": [{"id": 50, "type": "ExternalUrl", "title": "Syllabus", "external_url": "https://cs.example.com/syl"}]},
            ]),
            f"{base}/courses/101/assignments?per_page=100": FakeResponse([
                {"id": 7, "description": 'See <a href="/courses/101/files/999">handout</a>'},
            ]),
            f"{base}/courses/101/discussion_topics?per_page=100": lambda: HTTPError(f"{base}/courses/101/discussion_topics", 500, "Server Error", {}, io.BytesIO(b"")),
        })
        client = CR.CanvasRestClient(self.cfg, self.fake_tok, opener=opener)
        res = CR.cmd_materials(client, "101")
        self.assertEqual(res["channels"]["files"]["status"], "ok")
        self.assertEqual(res["channels"]["folder:11"]["status"], "restricted")
        self.assertEqual(res["channels"]["discussion_topics"]["status"], "error")
        self.assertEqual([f["remote_id"] for f in res["files"]], ["1", "2"])
        self.assertTrue(all(f["download_url"] is None for f in res["files"]))
        self.assertEqual(res["referenced_file_ids"], ["999"])
        self.assertEqual(res["links"][0]["url"], "https://cs.example.com/syl")
        # Ignoring discussion_topics skips calling it and marks ignored.
        res_ignored = CR.cmd_materials(client, "101", ignored=["discussion_topics"])
        self.assertEqual(res_ignored["channels"]["discussion_topics"]["status"], "ignored")

    def test_assignments_strips_scores_comments_and_descriptions(self):
        url = "https://lms.example.com/api/v1/courses/101/assignments?include[]=submission&per_page=100"
        opener = FakeOpener({
            url: FakeResponse([
                {
                    "id": 501,
                    "name": "HW1",
                    "published": True,
                    "due_at": "2026-09-20T23:59:00Z",
                    "lock_at": None,
                    "points_possible": 100,
                    "description": "<p>secret problem body</p>",
                    "submission_types": ["online_upload"],
                    "submission": {
                        "workflow_state": "graded",
                        "submitted_at": "2026-09-19T12:00:00Z",
                        "score": 95.0,
                        "grade": "A",
                        "submission_comments": [{"comment": "great job"}],
                    },
                },
                {
                    "id": 502,
                    "name": "In-class Quiz",
                    "published": True,
                    "due_at": "2026-09-22T10:00:00Z",
                    "lock_at": None,
                    "submission_types": ["on_paper"],
                    "submission": {"workflow_state": "unsubmitted"},
                },
            ])
        })
        client = CR.CanvasRestClient(self.cfg, self.fake_tok, opener=opener)
        res = CR.cmd_assignments(client, "101")
        serialized = json.dumps(res)
        for forbidden in ('"score"', '"grade"', '"comment"', '"submission_comments"', '"description"', '"points_possible"', "secret problem body", "great job"):
            self.assertNotIn(forbidden, serialized)
        self.assertEqual(res["assignments"][0]["submission_state"], "graded")
        self.assertFalse(res["assignments"][0]["offline"])
        self.assertTrue(res["assignments"][1]["offline"])

    def test_download_does_not_send_auth_to_cdn_host_and_missing_token_fails_cleanly(self):
        meta_url = "https://lms.example.com/api/v1/courses/101/files/42"
        cdn_url = "https://files.example.com/objects/42"
        pdf_bytes = b"%PDF-1.7\ncanvas-pdf\n"
        opener = FakeOpener({
            meta_url: FakeResponse({"id": 42, "url": cdn_url}),
            cdn_url: FakeResponse(pdf_bytes, content_type="application/pdf"),
        })
        client = CR.CanvasRestClient(self.cfg, self.fake_tok, opener=opener)
        dest = self.root / "out.pdf"
        res = CR.cmd_download(client, "101", "42", dest)
        self.assertEqual(res, {"ok": True, "size": len(pdf_bytes)})
        self.assertEqual(dest.read_bytes(), pdf_bytes)
        # First call (API host) carries Authorization; second call (CDN host) does NOT!
        cdn_headers = {k.lower() for k in opener.seen_requests[1][1]}
        self.assertNotIn("authorization", cdn_headers)
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(CR.CanvasAPIError, "CANVAS_API_TOKEN"):
                CR.read_token("CANVAS_API_TOKEN")


if __name__ == "__main__":
    unittest.main()
