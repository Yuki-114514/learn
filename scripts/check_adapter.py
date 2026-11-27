#!/usr/bin/env python3
"""Offline Adapter Protocol v1 conformance and privacy redline checker.

Validates either recorded JSON fixtures (`--fixture-dir <dir>`) or an
executable adapter configured via `--config <platform.json>`.
"""

import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[0]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import check_public_safety as CPS  # noqa: E402
import platform_sync as PS  # noqa: E402


CHANNEL_STATUSES = ("ok", "error", "restricted", "ignored")
SUBMISSION_STATES = ("unsubmitted", "submitted", "graded", "unknown")
FORBIDDEN_ASSIGNMENT_KEYS = {
    "score", "grade", "comments", "submission_comments", "description", "points_possible",
}
SENSITIVE_PERSISTED_RE = re.compile(r"(?:[?&](?:verifier|access_token|refresh_token|auth_token)=)", re.I)


def _valid_iso(value):
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        iso = value[:-1] + "+00:00" if value.endswith("Z") else value
        datetime.fromisoformat(iso)
        return True
    except ValueError:
        return False


def _check_persisted_text(where, value, errors):
    if not isinstance(value, str):
        return
    if SENSITIVE_PERSISTED_RE.search(value):
        errors.append(f"{where}: persisted field must not contain signed query parameters (verifier/token)")
    for match in CPS.BEARER_PATTERN.finditer(value):
        if CPS.looks_like_real_secret(match.group(1), min_len=12):
            errors.append(f"{where}: persisted field looks like it contains a real Bearer token")


def _walk_forbidden_keys(obj, where, errors):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in FORBIDDEN_ASSIGNMENT_KEYS:
                errors.append(f"{where}.{k}: forbidden assignment privacy field (must be stripped by adapter)")
            _walk_forbidden_keys(v, f"{where}.{k}", errors)
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            _walk_forbidden_keys(item, f"{where}[{i}]", errors)


def validate_capabilities(data):
    errors = []
    if not isinstance(data, dict):
        return ["capabilities: expected JSON object"]
    if data.get("protocol_version") != 1:
        errors.append(f"capabilities.protocol_version: expected 1, got {data.get('protocol_version')!r}")
    adapter = data.get("adapter")
    if not isinstance(adapter, str) or not re.fullmatch(r"[a-z0-9-]+", adapter):
        errors.append("capabilities.adapter: expected lowercase slug ([a-z0-9-]+)")
    if type(data.get("supports_download_cmd")) is not bool:
        errors.append("capabilities.supports_download_cmd: expected boolean")
    channels = data.get("channels")
    if not isinstance(channels, list) or not all(isinstance(c, str) and c.strip() for c in channels):
        errors.append("capabilities.channels: expected array of non-empty channel names")
    return errors


def validate_courses(data):
    errors = []
    if not isinstance(data, dict) or not isinstance(data.get("courses"), list):
        return ["courses: expected object with 'courses' array"]
    for idx, c in enumerate(data["courses"]):
        where = f"courses[{idx}]"
        if not isinstance(c, dict):
            errors.append(f"{where}: expected object")
            continue
        if not isinstance(c.get("remote_id"), str) or not c["remote_id"].strip():
            errors.append(f"{where}.remote_id: expected non-empty string")
        if not isinstance(c.get("name"), str) or not c["name"].strip():
            errors.append(f"{where}.name: expected non-empty string")
        term = c.get("term")
        if not isinstance(term, dict):
            errors.append(f"{where}.term: expected object")
            continue
        if not isinstance(term.get("id"), str):
            errors.append(f"{where}.term.id: expected string")
        for key in ("start_at", "end_at"):
            val = term.get(key)
            if val is not None and not _valid_iso(val):
                errors.append(f"{where}.term.{key}: expected ISO-8601 datetime or null")
    return errors


def validate_materials(data, expect_error_channel=None):
    errors = []
    if not isinstance(data, dict):
        return ["materials: expected JSON object"]
    channels = data.get("channels")
    if not isinstance(channels, dict):
        errors.append("materials.channels: expected object")
    else:
        for name, entry in channels.items():
            where = f"materials.channels.{name}"
            if not isinstance(entry, dict) or entry.get("status") not in CHANNEL_STATUSES:
                errors.append(f"{where}.status: expected one of {CHANNEL_STATUSES}")
                continue
            if entry["status"] == "error":
                err = entry.get("error")
                if not isinstance(err, str) or not err.strip():
                    errors.append(f"{where}.error: error channel must provide non-empty summary")
                else:
                    _check_persisted_text(f"{where}.error", err, errors)
        if expect_error_channel:
            ch = channels.get(expect_error_channel)
            if not isinstance(ch, dict) or ch.get("status") != "error":
                errors.append(f"materials.channels.{expect_error_channel}: expected status 'error'")
    files = data.get("files")
    if not isinstance(files, list):
        errors.append("materials.files: expected array")
    else:
        for idx, f in enumerate(files):
            where = f"materials.files[{idx}]"
            if not isinstance(f, dict):
                errors.append(f"{where}: expected object")
                continue
            if not isinstance(f.get("remote_id"), str) or not f["remote_id"].strip():
                errors.append(f"{where}.remote_id: expected non-empty string")
            if not isinstance(f.get("title"), str) or not f["title"].strip():
                errors.append(f"{where}.title: expected non-empty string")
            if f.get("size") is not None and (type(f.get("size")) is not int or f["size"] < 0):
                errors.append(f"{where}.size: expected non-negative integer or null")
            if type(f.get("locked")) is not bool:
                errors.append(f"{where}.locked: expected boolean")
            if f.get("page_url") is not None:
                if not isinstance(f["page_url"], str) or not f["page_url"].startswith("https://"):
                    errors.append(f"{where}.page_url: expected https:// URL or null")
                else:
                    _check_persisted_text(f"{where}.page_url", f["page_url"], errors)
            if f.get("download_url") is not None:
                if not isinstance(f["download_url"], str) or not f["download_url"].startswith("https://"):
                    errors.append(f"{where}.download_url: expected https:// URL or null")
            if f.get("updated_at") is not None and not _valid_iso(f["updated_at"]):
                errors.append(f"{where}.updated_at: expected ISO-8601 datetime or null")
            _check_persisted_text(f"{where}.title", f.get("title"), errors)
    links = data.get("links")
    if not isinstance(links, list):
        errors.append("materials.links: expected array")
    else:
        for idx, link in enumerate(links):
            where = f"materials.links[{idx}]"
            if not isinstance(link, dict):
                errors.append(f"{where}: expected object")
                continue
            if not isinstance(link.get("remote_id"), str) or not link["remote_id"].strip():
                errors.append(f"{where}.remote_id: expected non-empty string")
            if not isinstance(link.get("title"), str) or not link["title"].strip():
                errors.append(f"{where}.title: expected non-empty string")
            url = link.get("url")
            if not isinstance(url, str) or not url.startswith(("https://", "http://")):
                errors.append(f"{where}.url: expected http(s) URL")
            else:
                _check_persisted_text(f"{where}.url", url, errors)
    refs = data.get("referenced_file_ids")
    if not isinstance(refs, list) or not all(isinstance(r, str) and r.strip() for r in refs):
        errors.append("materials.referenced_file_ids: expected array of strings")
    return errors


def validate_assignments(data):
    errors = []
    if not isinstance(data, dict) or not isinstance(data.get("assignments"), list):
        return ["assignments: expected object with 'assignments' array"]
    for idx, a in enumerate(data["assignments"]):
        where = f"assignments[{idx}]"
        if not isinstance(a, dict):
            errors.append(f"{where}: expected object")
            continue
        _walk_forbidden_keys(a, where, errors)
        if not isinstance(a.get("remote_id"), str) or not a["remote_id"].strip():
            errors.append(f"{where}.remote_id: expected non-empty string")
        if not isinstance(a.get("name"), str) or not a["name"].strip():
            errors.append(f"{where}.name: expected non-empty string")
        if type(a.get("published")) is not bool:
            errors.append(f"{where}.published: expected boolean")
        for key in ("due_at", "lock_at", "submitted_at"):
            val = a.get(key)
            if val is not None and not _valid_iso(val):
                errors.append(f"{where}.{key}: expected ISO-8601 datetime or null")
        if a.get("submission_state") not in SUBMISSION_STATES:
            errors.append(f"{where}.submission_state: expected one of {SUBMISSION_STATES}")
        if type(a.get("offline")) is not bool:
            errors.append(f"{where}.offline: expected boolean")
        if a.get("url") is not None:
            if not isinstance(a["url"], str) or not a["url"].startswith("https://"):
                errors.append(f"{where}.url: expected https:// URL or null")
            else:
                _check_persisted_text(f"{where}.url", a["url"], errors)
    return errors


def check_fixture_dir(fixture_dir, expect_error_channel=None):
    base = Path(fixture_dir)
    errors = []
    checks = {}
    for name, fn in (
        ("capabilities", validate_capabilities),
        ("courses", validate_courses),
        ("materials", lambda d: validate_materials(d, expect_error_channel=expect_error_channel)),
        ("assignments", validate_assignments),
    ):
        path = base / f"{name}.json"
        if not path.is_file():
            err = [f"{name}: missing fixture file {path}"]
        else:
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                err = fn(payload)
            except (ValueError, OSError) as exc:
                err = [f"{name}: {exc}"]
        checks[name] = not err
        errors.extend(err)
    return {"ok": not errors, "mode": "fixture", "checks": checks, "errors": errors}


def check_live_adapter(config_path, course_ref=None, test_download_ref=None, expect_error_channel=None, cwd=ROOT):
    cfg_path, cfg = PS.load_platform_config(cwd, config_path)
    client = PS.AdapterClient(cfg["command"], cfg_path, cwd=cwd, retry_delay=0)
    errors = []
    checks = {}
    caps = client.call("capabilities")
    cap_err = validate_capabilities(caps)
    checks["capabilities"] = not cap_err
    errors.extend(cap_err)

    courses_payload = client.call("courses")
    crs_err = validate_courses(courses_payload)
    checks["courses"] = not crs_err
    errors.extend(crs_err)

    selected_ref = course_ref
    if selected_ref is None and not crs_err and courses_payload["courses"]:
        selected_ref = courses_payload["courses"][0]["remote_id"]

    if selected_ref is not None:
        mat_payload = client.materials(selected_ref)
        mat_err = validate_materials(mat_payload, expect_error_channel=expect_error_channel)
        checks["materials"] = not mat_err
        errors.extend(mat_err)

        asg_payload = client.call("assignments", "--course-ref", str(selected_ref))
        asg_err = validate_assignments(asg_payload)
        checks["assignments"] = not asg_err
        errors.extend(asg_err)

        if test_download_ref is not None:
            with tempfile.TemporaryDirectory() as tmp:
                dest = Path(tmp) / "probe.bin"
                dl = client.download(selected_ref, test_download_ref, dest)
                dl_err = []
                if not dl.get("ok") or not dest.is_file() or dest.stat().st_size == 0:
                    dl_err.append("download: expected ok=true and non-empty file written to --dest")
                checks["download"] = not dl_err
                errors.extend(dl_err)

    return {"ok": not errors, "mode": "adapter", "adapter": cfg["adapter"], "checks": checks, "errors": errors}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--fixture-dir", help="directory with capabilities.json, courses.json, materials.json, assignments.json")
    group.add_argument("--config", help="path to platform config JSON to test an executable adapter")
    parser.add_argument("--course-ref", help="remote course_id to probe in --config mode (default: first returned course)")
    parser.add_argument("--test-download", help="optional remote file_id to probe adapter download subcommand")
    parser.add_argument("--expect-error-channel", help="assert this channel reports status=='error' cleanly")
    args = parser.parse_args(argv)
    try:
        if args.fixture_dir:
            report = check_fixture_dir(args.fixture_dir, expect_error_channel=args.expect_error_channel)
        else:
            report = check_live_adapter(
                args.config,
                course_ref=args.course_ref,
                test_download_ref=args.test_download,
                expect_error_channel=args.expect_error_channel,
            )
    except (ValueError, PS.AdapterError, OSError) as exc:
        print(json.dumps({"ok": False, "errors": [f"{type(exc).__name__}: {str(exc)[:200]}"]}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
