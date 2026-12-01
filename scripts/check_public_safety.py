#!/usr/bin/env python3
"""Generic privacy and template-hygiene guard for the public repository.

Contains ONLY generic structural and pattern rules (never personal identifiers).
Optional local-only patterns can be supplied via `.privacy-patterns.local`
(git-ignored), `LEARN_PRIVACY_PATTERNS_FILE`, or `--extra-patterns`.
"""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]

FORBIDDEN_EXACT_PATHS = {
    "MEMORY.md",
    "state/current.json",
    "state/reviews.json",
    ".privacy-patterns.local",
}

FORBIDDEN_PREFIXES = (
    "config/",
    "state/progress/",
    "state/details/",
    "learning-log/",
    "materials/",
    "notes/",
    "output/",
    "tmp/",
    "plans/",
    "inspiration/",
    ".kilo/",
    ".obsidian/",
    ".tmp.drivedownload/",
    ".tmp.driveupload/",
)

FORBIDDEN_EXTENSIONS = {".pdf", ".ppt", ".pptx", ".doc", ".docx"}

CURRICULUM_ALLOWED_PREFIXES = (
    "curriculum/templates/",
    "curriculum/examples/",
)
CURRICULUM_ALLOWED_EXACT = {"curriculum/README.md"}

HOME_PATH_PATTERNS = (
    ("home-path", re.compile(r"(?<![A-Za-z0-9._:/-])/(?:Users|home)/([A-Za-z0-9._-]+)/")),
    ("home-path", re.compile(r"(?<![A-Za-z0-9._:/-])[A-Za-z]:\\Users\\([A-Za-z0-9._-]+)\\")),
)

EMAIL_PATTERN = re.compile(r"\b([A-Za-z0-9._%+-]+)@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
SAFE_EMAIL_DOMAINS = {
    "example.com",
    "example.org",
    "example.net",
    "users.noreply.github.com",
}

PRIVATE_KEY_PATTERN = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")

KNOWN_SECRET_PATTERNS = (
    ("github-token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("github-pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("api-secret-key", re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{15,}\b")),
)

BEARER_PATTERN = re.compile(r"\bBearer[ \t]+([^\s\"'`<>}{$,;)]+)")
VERIFIER_PATTERN = re.compile(
    r"\b(?:oauth_)?(?:verifier|access_token|refresh_token|api_key)\s*=\s*[\"']?([^\s\"'`<>}{$,;&)]+)",
    re.IGNORECASE,
)
ENV_SECRET_PATTERN = re.compile(
    r"\b[A-Z][A-Z0-9_]*(?:API_TOKEN|ACCESS_TOKEN|AUTH_TOKEN|SECRET|PASSWORD|COOKIE)\s*=\s*[\"']?([^\s\"'`<>}{$,;)]+)"
)

PLACEHOLDER_WORDS = (
    "your_", "your-", "example", "sample", "dummy", "placeholder", "changeme",
    "replace", "redacted", "fake", "test_token", "test-token", "my_token", "my-token",
    "token_here", "secret_here",
)


def is_placeholder_value(value):
    """Return True for documented placeholders and variable references rather than real secrets."""
    if not value:
        return True
    stripped = value.strip()
    if not stripped:
        return True
    if stripped[0] in "<{[$" or stripped[-1] in ">}]":
        return True
    if "$" in stripped or "{" in stripped or "}" in stripped or "<" in stripped or ">" in stripped:
        return True
    lower = stripped.lower()
    if any(word in lower for word in PLACEHOLDER_WORDS):
        return True
    # Repeated single placeholder characters such as XXXXXXXXXXXXXXXX or 000000000000.
    alnum = re.sub(r"[^A-Za-z0-9]", "", stripped)
    if len(alnum) >= 6 and len(set(alnum.lower())) <= 2:
        return True
    return False


def looks_like_real_secret(value, min_len):
    """Require realistic length and mixed character entropy so docs/code do not false-positive."""
    if len(value) < min_len or is_placeholder_value(value):
        return False
    has_digit = any(ch.isdigit() for ch in value)
    has_lower = any(ch.islower() for ch in value)
    has_upper = any(ch.isupper() for ch in value)
    has_sym = any(ch in "~._+/-:" for ch in value)
    classes = sum((has_digit, has_lower, has_upper, has_sym))
    # Pure lowercase/underscore identifiers or prose words are not high-entropy secrets.
    if not has_digit and classes < 3:
        return False
    return classes >= 2


def is_forbidden_path(rel_path):
    """Return a reason string if rel_path must never be tracked in the public template repo."""
    norm = rel_path.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    if norm in FORBIDDEN_EXACT_PATHS:
        return f"instance-owned file must not be tracked in template repo: {norm}"
    for prefix in FORBIDDEN_PREFIXES:
        if norm.startswith(prefix):
            return f"instance/local directory must not be tracked in template repo: {norm}"
    if norm.startswith("state/") and norm.endswith(".jsonl"):
        return f"state journal must not be tracked in template repo: {norm}"
    if norm.startswith("curriculum/"):
        if norm not in CURRICULUM_ALLOWED_EXACT and not any(norm.startswith(p) for p in CURRICULUM_ALLOWED_PREFIXES):
            return f"learner curriculum file outside templates/examples must not be tracked: {norm}"
    suffix = Path(norm).suffix.lower()
    if suffix in FORBIDDEN_EXTENSIONS:
        return f"copyrighted/binary document extension ({suffix}) must not be tracked: {norm}"
    return None


def load_extra_patterns(root, cli_path=None):
    """Load optional local-only supplemental regex patterns (one per line, # comments ignored)."""
    candidates = []
    if cli_path:
        candidates.append(Path(cli_path))
    env_path = os.environ.get("LEARN_PRIVACY_PATTERNS_FILE")
    if env_path:
        candidates.append(Path(env_path))
    local_file = Path(root) / ".privacy-patterns.local"
    if local_file.is_file():
        candidates.append(local_file)
    patterns = []
    seen_paths = set()
    for path in candidates:
        resolved = path.resolve()
        if resolved in seen_paths:
            continue
        seen_paths.add(resolved)
        if not resolved.is_file():
            raise ValueError(f"extra patterns file not found: {path}")
        for lineno, raw in enumerate(resolved.read_text(encoding="utf-8").splitlines(), 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            try:
                patterns.append((f"local-pattern:{path.name}:{lineno}", re.compile(line)))
            except re.error as exc:
                raise ValueError(f"{path}:{lineno}: invalid regex {line!r}: {exc}") from exc
    return patterns


def scan_text(rel_path, text, extra_patterns=()):
    """Scan UTF-8 text content of one file and return a list of finding dicts."""
    findings = []

    def add(rule, lineno, detail):
        findings.append({"path": rel_path, "line": lineno, "rule": rule, "detail": detail})

    for lineno, line in enumerate(text.splitlines(), 1):
        for rule, regex in HOME_PATH_PATTERNS:
            for match in regex.finditer(line):
                user = match.group(1)
                if not is_placeholder_value(user):
                    add(rule, lineno, f"absolute home path ({match.group(0)}...)")
        for match in EMAIL_PATTERN.finditer(line):
            domain = match.group(2).lower()
            if domain not in SAFE_EMAIL_DOMAINS:
                add("email", lineno, f"email address (@{domain})")
        if PRIVATE_KEY_PATTERN.search(line):
            add("private-key", lineno, "private key block header")
        for rule, regex in KNOWN_SECRET_PATTERNS:
            for match in regex.finditer(line):
                if not is_placeholder_value(match.group(0)):
                    add(rule, lineno, f"looks like a real {rule}")
        for match in BEARER_PATTERN.finditer(line):
            val = match.group(1)
            if looks_like_real_secret(val, min_len=16):
                add("bearer-token", lineno, "looks like a real Bearer token")
        for match in VERIFIER_PATTERN.finditer(line):
            val = match.group(1)
            if looks_like_real_secret(val, min_len=12):
                add("credential-param", lineno, "looks like a real credential/verifier value")
        for match in ENV_SECRET_PATTERN.finditer(line):
            val = match.group(1)
            if looks_like_real_secret(val, min_len=12):
                add("env-secret", lineno, "looks like a real secret assignment")
        for rule, regex in extra_patterns:
            if regex.search(line):
                add(rule, lineno, "matched local supplemental privacy pattern")
    return findings


def list_target_files(root, staged=False):
    """Return (mode, [repo-relative paths]) using git when available, else walking root."""
    root = Path(root)
    git_dir = root / ".git"
    if git_dir.exists():
        cmd = (["git", "-C", str(root), "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"]
               if staged else ["git", "-C", str(root), "ls-files", "-z"])
        proc = subprocess.run(cmd, capture_output=True)
        if proc.returncode == 0:
            raw = proc.stdout.decode("utf-8", errors="surrogateescape")
            paths = [p for p in raw.split("\x00") if p]
            return ("staged" if staged else "tracked"), paths
    if staged:
        raise ValueError("--staged requires a git repository")
    paths = []
    for p in sorted(root.rglob("*")):
        if ".git" in p.parts:
            continue
        if p.is_file() and not p.is_symlink():
            paths.append(p.relative_to(root).as_posix())
    return "walk", paths


def read_target_bytes(root, rel_path, staged=False):
    """Read staged index blob when --staged, else working-tree file bytes."""
    root = Path(root)
    if staged:
        proc = subprocess.run(["git", "-C", str(root), "show", f":{rel_path}"], capture_output=True)
        if proc.returncode == 0:
            return proc.stdout
    full = root / rel_path
    if full.is_symlink() or not full.is_file():
        return None
    return full.read_bytes()


def check_repo(root, staged=False, extra_patterns_path=None):
    """Run all path and content checks; return a structured report dict."""
    root = Path(root)
    extra = load_extra_patterns(root, extra_patterns_path)
    mode, rel_paths = list_target_files(root, staged=staged)
    findings = []
    checked = 0
    for rel in rel_paths:
        reason = is_forbidden_path(rel)
        if reason:
            findings.append({"path": rel, "line": 0, "rule": "forbidden-path", "detail": reason})
            continue
        raw = read_target_bytes(root, rel, staged=staged)
        if raw is None:
            continue
        checked += 1
        # Skip binary files (NUL byte in first 8 KB).
        if b"\x00" in raw[:8192]:
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        findings.extend(scan_text(rel, text, extra_patterns=extra))
    return {
        "ok": not findings,
        "mode": mode,
        "files_checked": checked,
        "extra_patterns_loaded": len(extra),
        "findings": findings,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="repository root to scan (default: repo root)")
    parser.add_argument("--staged", action="store_true", help="scan only git staged files (for pre-commit hooks)")
    parser.add_argument("--extra-patterns", help="optional path to local regex file (one regex per line)")
    args = parser.parse_args(argv)
    report = check_repo(args.root, staged=args.staged, extra_patterns_path=args.extra_patterns)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError) as exc:
        print(f"safety check error: {exc}", file=sys.stderr)
        sys.exit(2)
