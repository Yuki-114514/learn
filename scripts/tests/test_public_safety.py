"""Unit tests for scripts/check_public_safety.py."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_public_safety as guard  # noqa: E402


class PublicSafetyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_template_repository_itself_passes_full_scan(self):
        report = guard.check_repo(ROOT)
        self.assertTrue(report["ok"], json.dumps(report["findings"], ensure_ascii=False, indent=2))
        self.assertGreater(report["files_checked"], 30)

    def test_forbidden_paths_and_allowed_template_paths(self):
        blocked = (
            "MEMORY.md",
            "config/preferences.md",
            "config/platform.json",
            "config/deadlines.manual.json",
            "state/current.json",
            "state/reviews.json",
            "state/attempts.jsonl",
            "state/progress/foo.json",
            "state/details/foo-status.md",
            "learning-log/foo/2026-01-01.md",
            "curriculum/registry.md",
            "curriculum/my-course/COURSE.md",
            "materials/foo/slides.pdf",
            "notes/concept.md",
            "output/start-panel.html",
            "plans/draft.md",
            "inspiration/idea.md",
            ".kilo/state.json",
            ".obsidian/workspace.json",
            ".tmp.drivedownload/123",
            ".tmp.driveupload/456",
            "docs/handout.pdf",
            "docs/deck.pptx",
            "docs/notes.docx",
            ".privacy-patterns.local",
        )
        for rel in blocked:
            with self.subTest(blocked=rel):
                self.assertIsNotNone(guard.is_forbidden_path(rel))

        allowed = (
            "AGENTS.md",
            "state/README.md",
            "curriculum/README.md",
            "curriculum/templates/COURSE.md",
            "curriculum/templates/registry.md",
            "curriculum/examples/obsidian/COURSE.md",
            "system/PROTOCOL.md",
            "scripts/check_public_safety.py",
        )
        for rel in allowed:
            with self.subTest(allowed=rel):
                self.assertIsNone(guard.is_forbidden_path(rel))

    def test_placeholders_and_header_building_code_do_not_false_positive(self):
        safe_doc = "\n".join([
            "# Adapter setup guide",
            'export CANVAS_API_TOKEN="<token>"',
            'export CANVAS_API_TOKEN="$CANVAS_API_TOKEN"',
            'export CANVAS_API_TOKEN="${CANVAS_API_TOKEN}"',
            'export LMS_API_TOKEN="YOUR_API_TOKEN_HERE"',
            'Authorization: Bearer <token>',
            'Authorization: Bearer $CANVAS_API_TOKEN',
            'headers = {"Authorization": f"Bearer {token}"}',
            'headers = {"Authorization": "Bearer " + os.environ["CANVAS_API_TOKEN"]}',
            'url = "https://example.edu/oauth?verifier=<oauth-verifier>"',
            'url = "https://algs4.cs.princeton.edu/home/"',
            'path = "/Users/<username>/Projects/learn"',
            'email = "learner@example.com"',
            'noreply = "123456+handle@users.noreply.github.com"',
            'Bearer authentication is standard for REST APIs.',
        ])
        self.assertEqual(guard.scan_text("docs/ADAPTER-GUIDE.md", safe_doc), [])

    def test_realistic_secrets_home_paths_and_emails_are_flagged(self):
        # Construct realistic synthetic values dynamically so this test file itself stays clean.
        cases = (
            ("home-path", "/" + "Users/" + "alice/Downloads/hw1.pdf"),
            ("home-path", "/" + "home/" + "bob/work/course.md"),
            ("home-path", "C:\\" + "Users\\" + "charlie\\Desktop\\a.txt"),
            ("email", "alice." + "smith@" + "university.edu"),
            ("private-key", "-----BEGIN RSA " + "PRIVATE KEY-----"),
            ("github-token", "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2"),
            ("aws-access-key", "AKIA" + "1234567890ABCDEF"),
            ("bearer-token", "Authorization: Bearer " + "1024~AbCdEfGhIjKlMnOpQrSt"),
            ("credential-param", "https://lms.edu/cb?verifier=" + "9f8e7d6c5b4a3210fedcba"),
            ("env-secret", "CANVAS_API_TOKEN=" + "1024~AbCdEfGhIjKlMnOpQrSt"),
        )
        for expected_rule, sample in cases:
            with self.subTest(rule=expected_rule):
                findings = guard.scan_text("sample.txt", sample)
                rules = [f["rule"] for f in findings]
                self.assertIn(expected_rule, rules, findings)

    def test_local_supplemental_patterns_and_staged_git_mode(self):
        # Initialize an isolated git repo to test --staged and .privacy-patterns.local.
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        subprocess.run(["git", "-C", str(self.root), "config", "user.name", "Test"], check=True)
        subprocess.run(["git", "-C", str(self.root), "config", "user.email", "test@example.com"], check=True)
        (self.root / "README.md").write_text("# Clean readme\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.root), "add", "README.md"], check=True)
        res = guard.check_repo(self.root, staged=True)
        self.assertTrue(res["ok"], res)
        # Adding a local-only pattern file flags matching staged content without tracking the pattern file itself.
        secret_word = "Private" + "Campus" + "Codename"
        (self.root / ".privacy-patterns.local").write_text(f"# local comment\n{secret_word}\n", encoding="utf-8")
        (self.root / "README.md").write_text(f"# Readme mentioning {secret_word}\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.root), "add", "README.md"], check=True)
        res2 = guard.check_repo(self.root, staged=True)
        self.assertFalse(res2["ok"])
        self.assertEqual(res2["extra_patterns_loaded"], 1)
        self.assertTrue(any(f["rule"].startswith("local-pattern:") for f in res2["findings"]), res2)
        # Staging a forbidden instance file fails --staged immediately.
        (self.root / "README.md").write_text("# Clean again\n", encoding="utf-8")
        (self.root / "MEMORY.md").write_text("# personal memory\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.root), "add", "README.md", "MEMORY.md"], check=True)
        cli = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/check_public_safety.py"), "--root", str(self.root), "--staged"],
            capture_output=True, text=True,
        )
        self.assertEqual(cli.returncode, 1)
        payload = json.loads(cli.stdout)
        self.assertTrue(any(f["path"] == "MEMORY.md" and f["rule"] == "forbidden-path" for f in payload["findings"]))


if __name__ == "__main__":
    unittest.main()
