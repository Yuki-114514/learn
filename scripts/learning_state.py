#!/usr/bin/env python3
"""Planning, checks and rendering for the learning workspace, plus validated writers for state and the evidence journals."""

import argparse
from collections import Counter
from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


ROOT = Path(__file__).resolve().parents[1]
PRIORITY = {"high": 0, "normal": 1, "low": 2}
KIND = {"repair": 0, "weave": 1, "retention": 2}
SHARED_SKILLS = ("course-onboarding", "engineering-bridge", "goal-map",
                 "learn", "learn-workspace", "project-gate", "review-queue",
                 "session-close", "visual-teaching")
COURSE_REFS = ("contract", "coverage_index", "coverage_current", "status_detail", "progress", "evidence", "details", "last_evidence")
GLOBAL_REFS = ("misconceptions_detail", "decisions")
OPTIONAL_GLOBAL_REFS = ("migration_snapshot",)
TRACKING_FIELDS = ("baseline", "consecutive_coding_sessions_without_evidence")


def valid_course_id(value):
    return isinstance(value, str) and re.fullmatch(r"[a-z0-9]+(?:[-_][a-z0-9]+)*", value) is not None


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def write_text(path, content):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=f".{path.name}.", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(content)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def write_json(path, value):
    write_text(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def load(root):
    for ref in ("state/current.json", "state/reviews.json"):
        raw = Path(root) / ref
        if not raw.exists() and not raw.is_symlink():
            raise ValueError(
                f"workspace is not initialized (missing {ref}); "
                "run `python3 scripts/learning_state.py init` first (see state/README.md)"
            )
    return (read_json(workspace_file(root, "state/current.json")),
            read_json(workspace_file(root, "state/reviews.json")))


def detect_timezone(explicit=None, *, localtime_path=Path("/etc/localtime"), timezone_file=Path("/etc/timezone")):
    """Resolve an IANA timezone in 4 steps: explicit flag -> TZ env -> /etc/localtime -> /etc/timezone -> UTC."""
    if explicit is not None:
        try:
            ZoneInfo(explicit)
        except (ValueError, ZoneInfoNotFoundError) as exc:
            raise ValueError(f"invalid IANA timezone: {explicit!r}") from exc
        return explicit, "flag", None
    env_tz = (os.environ.get("TZ") or "").strip()
    if env_tz.startswith(":"):
        env_tz = env_tz[1:].strip()
    if env_tz:
        try:
            ZoneInfo(env_tz)
            return env_tz, "env:TZ", None
        except (ValueError, ZoneInfoNotFoundError):
            pass
    try:
        resolved = os.path.realpath(str(localtime_path))
        match = re.search(r"zoneinfo(?:\.[^/]+)?/(.+)$", resolved)
        if match:
            candidate = match.group(1)
            ZoneInfo(candidate)
            return candidate, "/etc/localtime", None
    except (OSError, ValueError, ZoneInfoNotFoundError):
        pass
    try:
        if timezone_file.is_file():
            candidate = timezone_file.read_text(encoding="utf-8").strip().splitlines()[0].strip()
            if candidate:
                ZoneInfo(candidate)
                return candidate, "/etc/timezone", None
    except (OSError, IndexError, ValueError, ZoneInfoNotFoundError):
        pass
    warning = ("could not auto-detect local IANA timezone; defaulted to UTC. "
               "Pass --timezone <IANA-TZ> (e.g. Asia/Tokyo, America/New_York) if you want local dates.")
    return "UTC", "fallback", warning


def _parse_contract_meta(contract_text, course_id):
    title = course_id
    for line in contract_text.splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
            break
    role_match = re.search(r"^[ \t]*-[ \t]*Scheduling role:[ \t]*`?([a-z0-9_-]+)`?", contract_text, re.MULTILINE)
    declared_role = role_match.group(1) if role_match else None
    mat_match = re.search(r"^[ \t]*-[ \t]*Local materials:[ \t]*(.*)$", contract_text, re.MULTILINE)
    materials = (mat_match.group(1).strip() if mat_match else "") or "—"
    return title, declared_role, materials


def _ensure_registry_row(root, course_id, title, contract_ref, materials, status):
    reg_path = Path(root) / "curriculum/registry.md"
    if not reg_path.exists():
        template = Path(root) / "curriculum/templates/registry.md"
        reg_path.parent.mkdir(parents=True, exist_ok=True)
        if template.is_file():
            reg_path.write_text(template.read_text(encoding="utf-8"), encoding="utf-8")
        else:
            reg_path.write_text(
                "# Course Registry\n\n| Course ID | Course | Contract | Local materials | Contract state |\n|---|---|---|---|---|\n",
                encoding="utf-8",
            )
    text = reg_path.read_text(encoding="utf-8")
    if f"`{course_id}`" in text:
        return
    row = f"| `{course_id}` | {cell(title)} | `{contract_ref}` | {cell(materials)} | `{status}` |"
    lines = text.splitlines()
    insert_at = None
    for idx, line in enumerate(lines):
        if line.strip().startswith("|---"):
            insert_at = idx + 1
            while insert_at < len(lines) and lines[insert_at].startswith("|"):
                insert_at += 1
            break
    if insert_at is None:
        lines.append(row)
    else:
        lines.insert(insert_at, row)
    write_text(reg_path, "\n".join(lines) + "\n")


def _parse_registry_statuses(text):
    """Extract {course_id: status} from 5-column Markdown table rows in curriculum/registry.md."""
    statuses = {}
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cols = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        if len(cols) < 5:
            continue
        cid = cols[0].strip("`").strip()
        if not valid_course_id(cid):
            continue
        statuses[cid] = cols[4].strip("`").strip()
    return statuses


def _update_registry_status(root, course_id, new_status):
    """Update the Contract state column for course_id in curriculum/registry.md if present as a table row."""
    reg_path = Path(root) / "curriculum/registry.md"
    if not reg_path.is_file():
        return False
    lines = reg_path.read_text(encoding="utf-8").splitlines()
    changed = False
    for idx, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            continue
        cols = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        if len(cols) >= 5 and cols[0].strip("`").strip() == course_id:
            cols[4] = f"`{new_status}`"
            lines[idx] = "| " + " | ".join(cols) + " |"
            changed = True
            break
    if changed:
        write_text(reg_path, "\n".join(lines) + "\n")
    return changed


def _build_initial_progress(root, course_entry):
    tracked, _ = coverage_items(root, course_entry)
    return {
        "schema_version": 1,
        "course": course_entry["course_id"],
        "modules": {},
        "items": {
            item_id: {"state": "untaught", "level": None, "updated_on": None, "note": "未教", "evidence": []}
            for item_id in sorted(tracked)
        },
    }


def _adopt_example_course(root, example_id, existing_roles, force=False):
    src_dir = Path(root) / "curriculum/examples" / example_id
    dst_dir = Path(root) / "curriculum" / example_id
    if dst_dir.exists():
        if force:
            shutil.rmtree(dst_dir)
    if not dst_dir.exists():
        shutil.copytree(src_dir, dst_dir)
    contract_ref = f"curriculum/{example_id}/COURSE.md"
    contract_text = (dst_dir / "COURSE.md").read_text(encoding="utf-8")
    title, declared_role, materials = _parse_contract_meta(contract_text, example_id)
    if declared_role in ("tooling", "independent"):
        role, status = declared_role, "ready"
    elif "primary" not in existing_roles:
        role, status = "primary", "active"
    elif "secondary" not in existing_roles:
        role, status = "secondary", "active"
    else:
        role, status = "semester", "ready"
    entry = {
        "course_id": example_id,
        "role": role,
        "status": status,
        "current_unit": "待起点诊断",
        "mastery_summary": "已启用示例课程，尚未记录学习证据",
        "next_action": "完整读取课程契约并执行起点诊断",
        "contract": contract_ref,
    }
    progress_override = None
    if role == "tooling":
        entry["confirmed_note_count"] = 0
        entry["current_unit"] = "工具能力清单"
        entry["next_action"] = "按需开启短会话完成工具清单验收"
    else:
        evidence_ref = f"learning-log/{example_id}/evidence.md"
        ev_path = Path(root) / evidence_ref
        ev_path.parent.mkdir(parents=True, exist_ok=True)
        if not ev_path.exists() or force:
            write_text(ev_path, f"# {example_id} Evidence Index\n\n")
        entry["evidence"] = evidence_ref
    if role == "independent":
        details_ref = f"state/details/{example_id}.md"
        det_path = Path(root) / details_ref
        det_path.parent.mkdir(parents=True, exist_ok=True)
        if not det_path.exists() or force:
            write_text(det_path, f"# {example_id} — 能力轨道状态\n\n- Baseline: `pending`\n")
        entry["details"] = details_ref
        entry["baseline"] = "pending"
        entry["consecutive_coding_sessions_without_evidence"] = 0
    cov_dir = dst_dir / "coverage"
    if (cov_dir / "index.md").is_file():
        module_files = sorted(p for p in cov_dir.glob("*.md") if p.name != "index.md")
        if module_files:
            first_mod = module_files[0]
            entry["current_unit"] = first_mod.stem
            entry["coverage_index"] = f"curriculum/{example_id}/coverage/index.md"
            entry["coverage_current"] = f"curriculum/{example_id}/coverage/{first_mod.name}"
            entry["status_detail"] = f"state/details/{example_id}-status.md"
            entry["progress"] = f"state/progress/{example_id}.json"
            progress_override = _build_initial_progress(root, entry)
            (Path(root) / entry["progress"]).parent.mkdir(parents=True, exist_ok=True)
            (Path(root) / entry["status_detail"]).parent.mkdir(parents=True, exist_ok=True)
            write_json(Path(root) / entry["progress"], progress_override)
            write_text(
                Path(root) / entry["status_detail"],
                render_status(entry, progress_override, current_ids(root, entry)),
            )
    _ensure_registry_row(root, example_id, title, contract_ref, materials, status)
    return entry, progress_override


def init_demo_workspace(root, timezone=None, on=None):
    """Initialize a sandbox demo workspace sharing scripts/fixtures/demo/ and curriculum/examples/.

    Always refuses if state/current.json or state/reviews.json already exists, even if --force is passed.
    """
    root = Path(root)
    for ref in ("state/current.json", "state/reviews.json"):
        p = root / ref
        if p.exists() or p.is_symlink():
            raise ValueError(
                f"refusing init --demo because {ref} already exists (even with --force). "
                "Try --demo in a separate clone or temporary directory so real learning state is never overwritten."
            )
    tz, tz_source, tz_warning = detect_timezone(timezone)
    fixtures_dir = root / "scripts/fixtures/demo"
    if not (fixtures_dir / "current.json").is_file():
        fixtures_dir = ROOT / "scripts/fixtures/demo"
    current = read_json(fixtures_dir / "current.json")
    reviews = read_json(fixtures_dir / "reviews.json")
    day = (on or datetime.now(ZoneInfo(tz)).date()).isoformat()
    current["timezone"] = tz
    pref_path = root / "config/preferences.md"
    if not pref_path.exists():
        pref_path.parent.mkdir(parents=True, exist_ok=True)
        pref_tmpl = root / "system/preferences.template.md"
        write_text(
            pref_path,
            pref_tmpl.read_text(encoding="utf-8") if pref_tmpl.is_file()
            else "# 个人学习偏好配置\n\n- `auto_commit_on_close: false`\n- `obsidian_close_reminder: false`\n",
        )
    reg_path = root / "curriculum/registry.md"
    reg_path.parent.mkdir(parents=True, exist_ok=True)
    reg_tmpl = root / "curriculum/templates/registry.md"
    write_text(
        reg_path,
        reg_tmpl.read_text(encoding="utf-8") if reg_tmpl.is_file()
        else "# Course Registry\n\n| Course ID | Course | Contract | Local materials | Contract state |\n|---|---|---|---|---|\n",
    )
    misc_path = root / current["misconceptions_detail"]
    misc_path.parent.mkdir(parents=True, exist_ok=True)
    write_text(misc_path, (fixtures_dir / "misconceptions.md").read_text(encoding="utf-8"))
    dec_path = root / current["decisions"]
    dec_path.parent.mkdir(parents=True, exist_ok=True)
    write_text(dec_path, (fixtures_dir / "decisions-archive.md").read_text(encoding="utf-8"))
    sample_text = (fixtures_dir / "sample-session.md").read_text(encoding="utf-8")
    for log_ref in current["recent_logs"]:
        lp = root / log_ref
        lp.parent.mkdir(parents=True, exist_ok=True)
        write_text(lp, sample_text)
    overrides = {}
    for c in current["courses"]:
        cid = c["course_id"]
        src_dir = root / "curriculum/examples" / cid
        if not (src_dir / "COURSE.md").is_file():
            src_dir = ROOT / "curriculum/examples" / cid
        dst_dir = root / "curriculum" / cid
        if not dst_dir.exists():
            shutil.copytree(src_dir, dst_dir)
        title, _, materials = _parse_contract_meta((dst_dir / "COURSE.md").read_text(encoding="utf-8"), cid)
        _ensure_registry_row(root, cid, title, c["contract"], materials, c["status"])
        if "evidence" in c:
            ev_path = root / c["evidence"]
            ev_path.parent.mkdir(parents=True, exist_ok=True)
            write_text(ev_path, f"# {cid} Evidence Index (Demo)\n\n")
        if "details" in c:
            det_path = root / c["details"]
            det_path.parent.mkdir(parents=True, exist_ok=True)
            write_text(det_path, f"# {cid} — 能力轨道状态（演示）\n\n- Baseline: `{c.get('baseline', 'pending')}`\n")
        if "progress" in c and "coverage_current" in c:
            progress = _build_initial_progress(root, c)
            overrides[cid] = progress
            (root / c["progress"]).parent.mkdir(parents=True, exist_ok=True)
            (root / c["status_detail"]).parent.mkdir(parents=True, exist_ok=True)
            write_json(root / c["progress"], progress)
            write_text(root / c["status_detail"], render_status(c, progress, current_ids(root, c)))
    (root / "state").mkdir(parents=True, exist_ok=True)
    errors, size = publish(root, current, reviews, day, overrides=overrides, reviews_changed=True)
    if errors:
        raise ValueError("init --demo validation failed: " + "; ".join(errors))
    result = {
        "ok": True,
        "initialized": True,
        "demo": True,
        "timezone": tz,
        "timezone_source": tz_source,
        "focus_course": current["focus_course"],
        "courses": [c["course_id"] for c in current["courses"]],
        "reviews": len(reviews["items"]),
        "memory_bytes": size,
    }
    if tz_warning:
        result["warning"] = tz_warning
    return result


def init_workspace(root, timezone=None, courses=(), force=False, on=None):
    """Initialize a fresh learning workspace (zero-course by default, or with selected bundled examples)."""
    root = Path(root)
    if not force and ((root / "state/current.json").exists() or (root / "state/reviews.json").exists()):
        raise ValueError(
            "workspace already initialized (state/current.json or state/reviews.json exists); "
            "pass --force to reinitialize"
        )
    tz, tz_source, tz_warning = detect_timezone(timezone)
    examples_root = root / "curriculum/examples"
    available = sorted(p.parent.name for p in examples_root.glob("*/COURSE.md")) if examples_root.is_dir() else []
    seen = set()
    for cid in courses:
        if not valid_course_id(cid):
            raise ValueError(f"invalid course ID: {cid!r}")
        if cid in seen:
            raise ValueError(f"duplicate --course: {cid}")
        seen.add(cid)
        if cid not in available:
            avail_text = ", ".join(available) if available else "none"
            raise ValueError(f"unknown example course {cid!r}; available under curriculum/examples/: {avail_text}")
    day = (on or datetime.now(ZoneInfo(tz)).date()).isoformat()
    created = []
    pref_path = root / "config/preferences.md"
    if not pref_path.exists() or force:
        pref_path.parent.mkdir(parents=True, exist_ok=True)
        pref_tmpl = root / "system/preferences.template.md"
        if pref_tmpl.is_file():
            write_text(pref_path, pref_tmpl.read_text(encoding="utf-8"))
        else:
            write_text(pref_path, "# 个人学习偏好配置\n\n- `auto_commit_on_close: false`\n- `obsidian_close_reminder: false`\n")
        created.append("config/preferences.md")
    reg_path = root / "curriculum/registry.md"
    if not reg_path.exists() or force:
        reg_path.parent.mkdir(parents=True, exist_ok=True)
        reg_tmpl = root / "curriculum/templates/registry.md"
        if reg_tmpl.is_file():
            write_text(reg_path, reg_tmpl.read_text(encoding="utf-8"))
        else:
            write_text(
                reg_path,
                "# Course Registry\n\n| Course ID | Course | Contract | Local materials | Contract state |\n|---|---|---|---|---|\n",
            )
        created.append("curriculum/registry.md")
    misc_path = root / "state/details/misconceptions.md"
    if not misc_path.exists() or force:
        misc_path.parent.mkdir(parents=True, exist_ok=True)
        write_text(misc_path, "# Misconceptions Index\n\n暂无已记录的重复误区。\n")
        created.append("state/details/misconceptions.md")
    dec_path = root / "learning-log/system/decisions-archive.md"
    if not dec_path.exists() or force:
        dec_path.parent.mkdir(parents=True, exist_ok=True)
        write_text(dec_path, "# System Decisions Archive\n\n- 工作区初始化完成。\n")
        created.append("learning-log/system/decisions-archive.md")
    course_entries, overrides, roles = [], {}, set()
    for cid in courses:
        entry, progress_override = _adopt_example_course(root, cid, roles, force=force)
        roles.add(entry["role"])
        course_entries.append(entry)
        if progress_override is not None:
            overrides[cid] = progress_override
    focus = next((c["course_id"] for c in course_entries if c["role"] != "tooling"),
                 course_entries[0]["course_id"] if course_entries else None)
    cadence = {}
    for c in course_entries:
        if c["role"] == "primary":
            cadence[c["course_id"]] = {"used": 0, "quota": 2}
        elif c["role"] == "secondary":
            cadence[c["course_id"]] = {"used": 0, "quota": 1}
    current = {
        "schema_version": 1,
        "focus_course": focus,
        "objective": "已初始化学习工作区；接入第一门课程后开始诊断式学习" if not course_entries
                     else f"开始推进 {focus}",
        "timezone": tz,
        "view_date": day,
        "last_learning_update": day,
        "cadence": cadence,
        "courses": course_entries,
        "project_gates": [],
        "recent_logs": [],
        "misconceptions_detail": "state/details/misconceptions.md",
        "decisions": "learning-log/system/decisions-archive.md",
    }
    reviews = {"schema_version": 1, "items": []}
    (root / "state").mkdir(parents=True, exist_ok=True)
    errors, size = publish(root, current, reviews, day, overrides=overrides, reviews_changed=True)
    if errors:
        raise ValueError("init validation failed: " + "; ".join(errors))
    result = {
        "ok": True,
        "initialized": True,
        "timezone": tz,
        "timezone_source": tz_source,
        "focus_course": focus,
        "courses": [c["course_id"] for c in course_entries],
        "memory_bytes": size,
        "created": created + ["state/current.json", "state/reviews.json", "MEMORY.md"],
    }
    if tz_warning:
        result["warning"] = tz_warning
    return result


def valid_date(value):
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def parse_iso_datetime(value):
    """Parse an ISO-8601 datetime string, accepting trailing 'Z' on Python 3.9+."""
    if not isinstance(value, str):
        raise ValueError("expected ISO datetime string")
    return datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)


def validate_data(current, reviews):
    """Validate shapes before relations; never dereference an invalid container."""
    errors = []

    def error(path, message):
        errors.append(f"{path}: {message}".encode("utf-8", errors="backslashreplace").decode("utf-8"))

    def container(value, kind, path):
        if not isinstance(value, kind):
            error(path, "expected object" if kind is dict else "expected array")
            return False
        return True

    def text(value, path):
        if not isinstance(value, str) or not value.strip() or "\x00" in value:
            error(path, "expected non-empty string without NUL")
            return False
        try:
            value.encode("utf-8")
        except UnicodeEncodeError:
            error(path, "expected UTF-8 encodable string")
            return False
        return True

    def course_id(value, path):
        if text(value, path) and not valid_course_id(value):
            error(path, "expected safe course ID: lowercase letters/digits separated by '-' or '_'")

    def fields(obj, names, path):
        for name in names:
            text(obj.get(name), f"{path}.{name}")

    def integer(value, path):
        if type(value) is not int or value < 0:
            error(path, "expected non-negative integer (not boolean)")

    def dates(obj, names, path):
        for name in names:
            if not valid_date(obj.get(name)):
                error(f"{path}.{name}", "expected ISO date YYYY-MM-DD")

    def objects(value, path):
        if container(value, list, path):
            for i, obj in enumerate(value):
                entry = f"{path}[{i}]"
                if container(obj, dict, entry):
                    yield obj, entry

    def strings(value, path):
        if container(value, list, path):
            for i, item in enumerate(value):
                text(item, f"{path}[{i}]")

    for value, path in ((current, "current"), (reviews, "reviews")):
        container(value, dict, path)
    if errors:
        return errors
    for value, path in ((current, "current"), (reviews, "reviews")):
        if type(value.get("schema_version")) is not int or value["schema_version"] != 1:
            error(f"{path}.schema_version", "expected version 1")
    fields(current, ("objective", "timezone") + GLOBAL_REFS, "current")
    for opt_ref in OPTIONAL_GLOBAL_REFS:
        if current.get(opt_ref) is not None:
            text(current[opt_ref], f"current.{opt_ref}")
    courses = current.get("courses")
    if "focus_course" not in current:
        error("current.focus_course", "required field (null allowed only when courses is empty)")
    elif current["focus_course"] is None:
        if not (isinstance(courses, list) and len(courses) == 0):
            error("current.focus_course", "expected safe course ID when courses is non-empty")
    else:
        course_id(current["focus_course"], "current.focus_course")
    dates(current, ("view_date", "last_learning_update"), "current")
    if isinstance(current.get("timezone"), str):
        try:
            ZoneInfo(current["timezone"])
        except (ValueError, ZoneInfoNotFoundError):
            error("current.timezone", "invalid IANA timezone")
    if container(current.get("cadence"), dict, "current.cadence"):
        for cid, cadence in current["cadence"].items():
            path = f"current.cadence.{cid}"
            course_id(cid, path)
            if container(cadence, dict, path):
                for field in ("used", "quota"):
                    integer(cadence.get(field), f"{path}.{field}")
    for c, path in objects(courses, "current.courses"):
        course_id(c.get("course_id"), f"{path}.course_id")
        fields(c, ("role", "status", "current_unit", "mastery_summary", "next_action", "contract"), path)
        fields(c, tuple(k for k in COURSE_REFS if k in c and k != "contract"), path)
        if any(k in c for k in TRACKING_FIELDS):
            fields(c, ("baseline", "details"), path)
            integer(c.get("consecutive_coding_sessions_without_evidence"),
                    f"{path}.consecutive_coding_sessions_without_evidence")
        if "confirmed_note_count" in c:
            integer(c["confirmed_note_count"], f"{path}.confirmed_note_count")
    for g, path in objects(current.get("project_gates"), "current.project_gates"):
        course_id(g.get("course"), f"{path}.course")
        fields(g, ("project", "state", "blocker"), path)
    strings(current.get("recent_logs"), "current.recent_logs")

    items = reviews.get("items")
    for r, path in objects(items, "reviews.items"):
        course_id(r.get("course"), f"{path}.course")
        fields(r, ("review_id", "target", "context"), path)
        for field, allowed in (("priority", PRIORITY), ("kind", KIND),
                               ("lifecycle", ("open", "completed")),
                               ("mode", ("question", "observation"))):
            if not isinstance(r.get(field), str) or r[field] not in allowed:
                error(f"{path}.{field}", "expected one of " + ", ".join(allowed))
        dates(r, ("due_on", "last_evidence_on"), path)
        for field in ("first_due_on", "defer_count", "carrier"):
            if field not in r:
                error(f"{path}.{field}", "required field (null allowed)")
        if r.get("first_due_on") is not None:
            dates(r, ("first_due_on",), path)
        if r.get("defer_count") is not None:
            integer(r["defer_count"], f"{path}.defer_count")
        for field in ("carrier", "import_source", "imported_status", "next_criterion_id"):
            if r.get(field) is not None:
                text(r[field], f"{path}.{field}")
        if type(r.get("must_next_session")) is not bool:
            error(f"{path}.must_next_session", "expected boolean")
        strings(r.get("evidence_paths"), f"{path}.evidence_paths")
        for event, entry in objects(r.get("deferrals", []), f"{path}.deferrals"):
            dates(event, ("recorded_on", "previous_due_on", "due_on"), entry)
            fields(event, ("reason", "evidence_path"), entry)
        for criterion, entry in objects(r.get("remaining_criteria"), f"{path}.remaining_criteria"):
            fields(criterion, ("criterion_id", "target"), entry)
        for delegated, entry in objects(r.get("delegated_criteria", []), f"{path}.delegated_criteria"):
            fields(delegated, ("review_id", "criterion_id"), entry)

    # Relations only run when all fields they consume have valid shapes/types.
    if errors:
        return errors
    course_ids = [c["course_id"] for c in courses]
    if len(set(course_ids)) != len(course_ids):
        error("current.courses", "duplicate course_id")
    if course_ids:
        if current["focus_course"] not in course_ids:
            error("current.focus_course", "course is not registered in current state")
    elif current["focus_course"] is not None:
        error("current.focus_course", "must be null when courses is empty")
    for role in ("primary", "secondary"):
        if sum(c["role"] == role for c in courses) > 1:
            error("current.courses", f"multiple {role} courses")
    for cid in current["cadence"]:
        if cid not in course_ids:
            error(f"current.cadence.{cid}", "unknown course")
    for i, g in enumerate(current["project_gates"]):
        if g["course"] not in course_ids:
            error(f"current.project_gates[{i}].course", "unknown course")
    if len(current["recent_logs"]) > 15 or len(set(current["recent_logs"])) != len(current["recent_logs"]):
        error("current.recent_logs", "must contain at most 15 unique paths")
    ids = [r["review_id"] for r in items]
    if len(set(ids)) != len(ids):
        error("reviews.items", "duplicate review_id")
    for i, r in enumerate(items):
        path = f"reviews.items[{i}]"
        if r["course"] not in course_ids:
            error(f"{path}.course", "unknown course")
        first, count = r["first_due_on"], r["defer_count"]
        if first is not None and first > r["due_on"]:
            error(f"{path}.first_due_on", "must not be after due_on")
        if (first is None or count is None) and not r.get("import_source"):
            error(path, "new reviews require known first_due_on and defer_count")
        if not r["evidence_paths"]:
            error(f"{path}.evidence_paths", "no trigger evidence")
        if r["mode"] == "observation" and not r["carrier"]:
            error(f"{path}.carrier", "observation requires a carrier")
        criteria = r["remaining_criteria"]
        criteria_ids = [c["criterion_id"] for c in criteria]
        if len(set(criteria_ids)) != len(criteria_ids):
            error(f"{path}.remaining_criteria", "duplicate criterion_id")
        if r["lifecycle"] == "open" and not criteria:
            error(f"{path}.remaining_criteria", "open review has no remaining criterion")
        if r["lifecycle"] == "completed" and criteria:
            error(f"{path}.remaining_criteria", "completed review still has remaining criteria")
        for j, delegated in enumerate(r.get("delegated_criteria", [])):
            entry = f"{path}.delegated_criteria[{j}]"
            if delegated["review_id"] not in ids or delegated["review_id"] == r["review_id"]:
                error(f"{entry}.review_id", "invalid delegated review")
            if delegated["criterion_id"] in criteria_ids:
                error(f"{entry}.criterion_id", "delegated criterion also remains locally")
    return errors


def urgency(r, on):
    return "overdue" if r["due_on"] < on else "due" if r["due_on"] == on else "scheduled"


def sort_key(r, on):
    # An explicit unfulfilled next-session commitment precedes the ordinary order.
    deferred_high = r["priority"] == "high" and ((r.get("defer_count") or 0) > 0 or bool(r.get("deferrals")))
    commitment = 0 if r.get("must_next_session", False) else 1 if deferred_high else 2
    return (commitment,
            {"overdue": 0, "due": 1, "scheduled": 2}[urgency(r, on)],
            PRIORITY[r["priority"]], KIND[r["kind"]],
            r.get("first_due_on") or r["due_on"], r["review_id"])


def brief(r, on):
    return {k: r[k] for k in ("review_id", "course", "kind", "priority", "mode", "carrier", "due_on")} | {
        "urgency": urgency(r, on), "remaining_criteria": len(r["remaining_criteria"]),
        "next_criterion_id": r["remaining_criteria"][0]["criterion_id"]}


def paused_courses(current):
    return {c["course_id"] for c in current["courses"] if c["status"] == "paused"}


def plan(current, reviews, on, carriers=()):
    opened = [r for r in reviews["items"] if r["lifecycle"] == "open"]
    # A paused course keeps its stop point; its reviews wait for one re-entry diagnostic
    # instead of aging in the queue, so they are neither scheduled nor counted as overdue.
    paused = paused_courses(current)
    frozen = [r for r in opened if r["course"] in paused]
    live = [r for r in opened if r["course"] not in paused]
    due = sorted((r for r in live if r["due_on"] <= on), key=lambda r: sort_key(r, on))
    # A session asks only its own course's questions; another course's keep their dates for that
    # course's next session. Observations stay global: they ride on a real carrier and ask nothing.
    asked = [r for r in due if r["mode"] == "question"]
    focus = current["focus_course"]
    questions = [r for r in asked if focus is not None and r["course"] == focus]
    observations = [r for r in due if r["mode"] == "observation"]
    oldest_high = any(r["priority"] == "high" and
                      (date.fromisoformat(on) - date.fromisoformat(r.get("first_due_on") or r["due_on"])).days > 7
                      for r in questions)
    if focus is None:
        budget = 0
    else:
        budget = 3 if oldest_high else 2 if len(questions) >= 3 else 1
    return {
        "as_of": on, "timezone": current["timezone"], "focus_course": focus,
        "counts": {"total": len(reviews["items"]), "open": len(opened),
                   "completed": len(reviews["items"]) - len(opened), "frozen": len(frozen),
                   **{s: sum(urgency(r, on) == s for r in live) for s in ("overdue", "due", "scheduled")}},
        "due_by_course": dict(sorted(Counter(r["course"] for r in asked).items(), key=lambda kv: (-kv[1], kv[0]))),
        "question_budget": budget,
        "pressure": "high-over-7-days" if oldest_high else "backlog" if len(questions) >= 3 else "normal",
        "selected_questions": [brief(r, on) for r in questions[:budget]],
        "remaining_due_questions": [brief(r, on) for r in questions[budget:]],
        "eligible_observations": [brief(r, on) for r in observations if r["carrier"] in carriers],
        "waiting_for_carrier": [brief(r, on) for r in observations if r["carrier"] not in carriers],
        "open_by_kind": dict(Counter(r["kind"] for r in live)),
        "frozen_by_course": dict(Counter(r["course"] for r in frozen)),
    }


# The view lists only the head of the queue so its size does not grow with every open review.
REVIEW_ROWS = 10
# State keeps 15 recent logs for writers; the view needs only the newest few as recovery pointers.
LOG_ROWS = 5
BUDGET = 15000
# Per-cell caps keep the view growing with course count, not with session history;
# per-concept state goes to each course's status_detail file.
CELL_CAPS = {"current_unit": 150, "mastery_summary": 300, "next_action": 240}
DASHBOARD_FIELDS = tuple(CELL_CAPS)
# unrecorded: imported coverage item without a per-item status yet; reconcile from logs when it comes up.
PROGRESS_STATES = {"unrecorded": "未核", "untaught": "未教", "taught": "已教", "verified": "已验证"}
PAGE_RANGES = re.compile(r"^\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*$")
# A generated page grows only with the current module's item count while each note stays short.
NOTE_CAP = 240
LEVELS = tuple(f"M{n}" for n in range(7))
# A coverage item row starts with a full dotted ID (course.module.item); module rows have two parts.
ITEM_ROW = re.compile(r"^\| `?([a-z0-9][a-z0-9-]*(?:\.[a-z0-9-]+){2,})`? \|(.*)$")
# The dashboard appends this pointer to each summary; a copy typed into state would render twice.
STATUS_POINTER = "（摘要；完整状态 `{}`）"
# Zero-padded MM-DD (optionally with a year), so exercise numbers such as 5-10 are not read as dates.
DATE_TOKEN = re.compile(r"(?<![\d.-])(?:(\d{4})-)?(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])(?![\d-])")
LEVEL_IN_NOTE = re.compile(r"(?<![A-Za-z0-9])M[2-6](?![0-9])")
# A date this many days behind still reads as current; older ones mean the cell was not refreshed.
DATE_GRACE_DAYS = 2
# Source-agnostic deadline view and snapshot; generated by a sync script or manual deadline tool.
DEADLINES_VIEW = "materials/DEADLINES.md"
DEADLINE_SNAPSHOT = "materials/deadlines.json"
PANEL_DAYS = 14
PREP_DIR = "output/prep"
# Open reviews per course before a new one must merge into an existing review.
REVIEW_CAP = 8
ATTEMPTS = "state/attempts.jsonl"
SESSIONS = "state/sessions.jsonl"
# after-teaching: right after teaching or hints; exit-test: same session, new context, no materials;
# cold: a later session without re-teaching first.
CONDITIONS = ("after-teaching", "exit-test", "cold")
SUPPORT = ("none", "light", "heavy", "given")
# slip: the method holds but arithmetic or copying went wrong.
RESULTS = ("correct", "slip", "wrong")
TIERS = ("light", "standard", "deep", "delegate")
SESSION_KINDS = ("lecture", "practice", "homework")
COURSE_CELLS = {"unit": "current_unit", "summary": "mastery_summary", "next": "next_action"}
COURSE_ROLES = ("primary", "secondary", "semester", "independent", "tooling")
COURSE_STATUSES = ("onboarding", "planned", "ready", "active", "paused", "maintenance", "completed", "archived")


def cell(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def render(current, reviews):
    on = current["view_date"]
    selection, paused = plan(current, reviews, on), paused_courses(current)
    focus_display = f"`{current['focus_course']}`" if current["focus_course"] else "none（尚未添加课程）"
    cadence_display = "；".join(f"{k} {v['used']}/{v['quota']}" for k, v in current["cadence"].items()) or "无"
    review_next = " → ".join(f"`{r['review_id']}`" for r in selection["selected_questions"]) or "无"
    lines = ["# Learning State", "",
             "> 生成视图，请勿手改。事实来源：`state/current.json`、`state/reviews.json`；详细证据在 learning-log。",
             "> 恢复时运行 `python3 scripts/learning_state.py resume`（讲课不排复习；做题会话另跑 `plan --course <课程>` 取本课到期复习）；本页日期只是生成快照。", "",
             "## Global State", "",
             f"- View date: {on}；最后学习证据更新：{current['last_learning_update']}",
             f"- Session focus: {focus_display}",
             f"- Current objective: {current['objective']}",
             f"- Cadence: {cadence_display}",
             f"- 做题会话先做（生成日，焦点课）：{review_next}",
             "- 真实代码观察项随载体执行，不占问答名额；主线开始前不要泄露待观察动作。", "",
             "## Course Dashboard", "",
             "| Course | Role / state | Current unit | Verified summary | Next action |",
             "|---|---|---|---|---|"]
    active_rows = [c for c in current["courses"] if c["status"] != "archived" and c["course_id"] not in paused]
    for c in active_rows:
        summary = c["mastery_summary"] + (STATUS_POINTER.format(c["status_detail"]) if "status_detail" in c else "")
        lines.append("| " + " | ".join(cell(v) for v in (c["course_id"], c["role"] + " / " + c["status"], c["current_unit"], summary, c["next_action"])) + " |")
    if not current["courses"]:
        lines += ["", "尚未注册课程。可接入一门自己的课程，或从 `curriculum/examples/` 参照示例。"]
    if paused:
        lines += ["", "暂停：" + "、".join(f"`{cid}`" for cid in sorted(paused))
                  + "。停止点保留在各自 state；复课按 PROTOCOL §9，恢复材料用 `resume --course <课程>`。"]
    lines += ["", "## Evidence Routes", "", "只读本次焦点和选中复习所需的材料；不默认通读完整 evidence 或历史快照。", ""]
    for c in (c for c in current["courses"] if c["course_id"] not in paused):
        refs = [c[k] for k in ("contract", "coverage_index", "coverage_current", "evidence", "details") if k in c]
        lines.append(f"- {c['course_id']}: " + "；".join(f"`{p}`" for p in refs))
    for tracked in (c for c in current["courses"]
                    if c["course_id"] not in paused and all(k in c for k in TRACKING_FIELDS)):
        lines.append(
            f"- Capability track ({tracked['course_id']}): baseline `{tracked['baseline']}`；"
            f"连续无工程证据的实质代码会话 `{tracked['consecutive_coding_sessions_without_evidence']}`；"
            f"详细操作边界按需读 `{tracked['details']}`。"
        )
    counts = selection["counts"]
    frozen = (f"冻结 {counts['frozen']} 项（课程暂停：{'、'.join(sorted(selection['frozen_by_course']))}；复课时做重入诊断）；"
              if counts["frozen"] else "")
    by_course = "、".join(f"`{cid}` {n}" for cid, n in selection["due_by_course"].items())
    lines += [f"- 误区检索：`{current['misconceptions_detail']}`；按当前概念与最近证据日期定位，历史已解除项不重教。", "",
              "## Review Queue", "",
              f"开放 {counts['open']} 项；逾期 {counts['overdue']}，当日到期 {counts['due']}，未来 {counts['scheduled']}；{frozen}已完成 {counts['completed']} 项保留在 state，不默认加载。",
              *([f"到期问答按课：{by_course}；各在本课做题会话里做。"] if by_course else []),
              "", "| Review ID | Course | Kind | Priority | Due | Urgency | Mode / carrier |",
              "|---|---|---|---|---|---|---|"]
    opened = sorted((r for r in reviews["items"] if r["lifecycle"] == "open" and r["course"] not in paused),
                    key=lambda r: (r["course"] != current["focus_course"], sort_key(r, on)))
    for r in opened[:REVIEW_ROWS]:
        values = (r["review_id"], r["course"], r["kind"], r["priority"], r["due_on"], urgency(r, on), r["carrier"] or r["mode"])
        lines.append("| " + " | ".join(cell(v) for v in values) + " |")
    if len(opened) > REVIEW_ROWS:
        lines += ["", f"本场课程在前，仅列前 {REVIEW_ROWS} 项，其余 {len(opened) - REVIEW_ROWS} 项未列出；某课的到期项见 `python3 scripts/learning_state.py plan --course <课程>`。"]
    lines += ["", "详情：`python3 scripts/learning_state.py review <review-id>`；只取选中项。目标与教师材料若向学习者暴露了答案，须按 learn-workspace 记录提示污染。", "",
              "## Project Gates", "", "| Course | Project | State | Blocking condition |", "|---|---|---|---|"]
    for g in current["project_gates"]:
        lines.append("| " + " | ".join(cell(g[k]) for k in ("course", "project", "state", "blocker")) + " |")
    lines += ["", "## Recent Learning Logs", ""] + ([f"- `{p}`" for p in current["recent_logs"][:LOG_ROWS]] or ["- 暂无会话日志。"])
    if len(current["recent_logs"]) > LOG_ROWS:
        lines.append(f"- 更早 {len(current['recent_logs']) - LOG_ROWS} 条见 `state/current.json` 的 recent_logs。")
    lines += ["", "## Decisions", "", f"- `{current['decisions']}`"]
    if current.get("migration_snapshot"):
        lines.append(f"- 迁移前原文：`{current['migration_snapshot']}`（历史档案，不作为当前状态）。")
    lines.append("")
    return "\n".join(lines)


def budget_errors(output, current, course_ids=None):
    """Name the exact overage and the cells to cut, so a writer can fix it in one pass."""
    size = len(output.encode())
    if size <= BUDGET:
        return []
    cells = [(len(c[f].encode()), f"{c['course_id']}.{f}") for c in current["courses"]
             if c["status"] not in ("archived", "paused") and (course_ids is None or c["course_id"] in course_ids)
             for f in DASHBOARD_FIELDS]
    largest = "，".join(f"{name} {n} B" for n, name in sorted(cells, reverse=True)[:5])
    return [f"MEMORY.md: render exceeds the 15 KB recovery budget: {size} bytes, "
            f"{size - BUDGET} over; dashboard cells by size: {largest}"]


def workspace_file(root, ref, allow_missing=False):
    """Resolve only workspace files, rejecting traversal and broken/external links."""
    try:
        relative = Path(ref)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("expected a workspace-relative path without '..'")
        path = root / relative
        destination = path.resolve(strict=not allow_missing)
        if not destination.is_relative_to(root.resolve()):
            raise ValueError("non-workspace reference")
        if not destination.is_file():
            if not (allow_missing and not path.is_symlink() and not destination.exists()
                    and destination.parent.is_dir()):
                raise ValueError("missing or non-file reference")
        return destination
    except (ValueError, OSError, RuntimeError) as exc:
        raise ValueError(f"{ref}: {exc}") from exc


def publication_preflight(root, current, reviews, overrides=None):
    """Check data and dependencies without requiring an up-to-date generated view.

    `overrides` maps course IDs to edited progress not yet on disk, so writers validate before writing.
    """
    errors = validate_data(current, reviews)
    if errors:
        return errors
    references = [current[k] for k in GLOBAL_REFS]
    references += [current[k] for k in OPTIONAL_GLOBAL_REFS if current.get(k) is not None]
    references += current["recent_logs"]
    for c in current["courses"]:
        references += [c[k] for k in COURSE_REFS if k in c]
    for r in reviews["items"]:
        references += r["evidence_paths"] + ([r["import_source"]] if r.get("import_source") else [])
        references += [d["evidence_path"] for d in r.get("deferrals", []) if d.get("evidence_path")]

    def resolve(ref, allow_missing=False):
        try:
            return workspace_file(root, ref, allow_missing)
        except ValueError as exc:
            errors.append(str(exc))
            return None

    for ref in sorted(set(references)):
        resolve(ref)
    resolve("MEMORY.md", allow_missing=True)
    registry_path = resolve("curriculum/registry.md")
    if registry_path is not None:
        try:
            registry = registry_path.read_text(encoding="utf-8")
        except (ValueError, OSError) as exc:
            errors.append(f"curriculum/registry.md: {exc}")
        else:
            for i, c in enumerate(current["courses"]):
                if f"`{c['course_id']}`" not in registry:
                    errors.append(f"current.courses[{i}].course_id: absent from curriculum/registry.md: {c['course_id']}")
    resolve("system/PROTOCOL.md")
    source, alias = resolve("AGENTS.md"), resolve("CLAUDE.md")
    if source is not None and alias is not None and alias != source:
        errors.append("CLAUDE.md: no longer points to AGENTS.md")
    for name in SHARED_SKILLS:
        source = resolve(f".claude/skills/{name}/SKILL.md")
        alias = resolve(f".agents/skills/{name}/SKILL.md")
        if source is not None and alias is not None and alias != source:
            errors.append(f".agents/skills/{name}/SKILL.md: broken shared skill entry")
    if errors:
        return errors
    return cap_errors(root, current) + progress_errors(root, current, overrides)


def cap_errors(root, current):
    """Name each over-cap cell so a writer knows exactly what to move, and where to."""
    errors = []
    for i, c in enumerate(current["courses"]):
        if c["status"] == "archived":
            continue
        path = f"current.courses[{i}]"
        for field, cap in CELL_CAPS.items():
            size = len(c[field].encode())
            if size > cap:
                fix = f"move per-item detail to {c['progress']}" if "progress" in c else "shorten it"
                errors.append(f"{path}.{field}: {size} B exceeds {cap} B cap by {size - cap} "
                              f"({c['course_id']}); keep a one-line verdict, {fix}")
        if "status_detail" in c and STATUS_POINTER.partition("`")[0] in c["mastery_summary"]:
            errors.append(f"{path}.mastery_summary: contains the generated status pointer "
                          f"({c['course_id']}); remove it, the dashboard appends it")
        if "coverage_current" in c:
            for field in ("status_detail", "progress"):
                if field not in c:
                    errors.append(f"{path}.{field}: required for courses with coverage_current ({c['course_id']})")
    return errors


def load_progress(root, course):
    return read_json(workspace_file(root, course["progress"]))


def coverage_items(root, course):
    """Item IDs declared in the course's coverage tables, split into tracked and context rows."""
    tracked, context = set(), set()
    directory = workspace_file(root, course["coverage_current"]).parent
    for path in sorted(directory.glob("*.md")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if match := ITEM_ROW.match(line):
                cells = [cell.strip() for cell in match.group(2).split("|")]
                (context if any(cell.startswith("context") for cell in cells) else tracked).add(match.group(1))
    return tracked, context


def progress_errors(root, current, overrides=None):
    """Validate per-item progress files against their schema and the course's coverage tables."""
    errors = []
    for i, c in enumerate(current["courses"]):
        if "progress" not in c or c["status"] == "archived":
            continue
        ref, start = c["progress"], len(errors)
        if "coverage_current" not in c or "status_detail" not in c:
            errors.append(f"current.courses[{i}].progress: needs coverage_current and status_detail ({c['course_id']})")
            continue
        try:
            progress = (overrides or {}).get(c["course_id"]) or load_progress(root, c)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        if not isinstance(progress, dict) or progress.get("schema_version") != 1 or progress.get("course") != c["course_id"]:
            errors.append(f"{ref}: expected schema_version 1 and course {c['course_id']}")
            continue
        items, modules = progress.get("items"), progress.get("modules", {})
        notes = progress.get("course_notes", [])
        if not isinstance(items, dict) or not isinstance(modules, dict) or not isinstance(notes, list):
            errors.append(f"{ref}: expected items/modules objects and course_notes array")
            continue
        for module, entry in modules.items():
            if not isinstance(entry, dict) or not all(isinstance(n, str) and n.strip() for n in entry.get("notes", [])):
                errors.append(f"{ref}.modules.{module}: expected non-empty notes strings")
                continue
            for deck, by_status in entry.get("pages", {}).items():
                seen = set()
                for status, ranges in (by_status.items() if isinstance(by_status, dict) else [(None, None)]):
                    if not isinstance(ranges, str) or not PAGE_RANGES.match(ranges):
                        errors.append(f"{ref}.modules.{module}.pages.{deck}: expected {{status: \"1-3,5\"}} ranges")
                        break
                    pages = page_set(ranges)
                    if pages & seen:
                        errors.append(f"{ref}.modules.{module}.pages.{deck}: page listed under two statuses")
                    seen |= pages
        if not all(isinstance(n, str) and n.strip() for n in notes):
            errors.append(f"{ref}.course_notes: expected non-empty strings")
        for item_id, item in items.items():
            path = f"{ref}.items.{item_id}"
            if not isinstance(item, dict):
                errors.append(f"{path}: expected object")
                continue
            if item.get("state") not in PROGRESS_STATES:
                errors.append(f"{path}.state: expected one of " + ", ".join(PROGRESS_STATES))
            if item.get("level") is not None and item["level"] not in LEVELS:
                errors.append(f"{path}.level: expected null or M0–M6")
            if item.get("state") == "verified" and item.get("level") is None:
                errors.append(f"{path}.level: verified items need a level")
            if not isinstance(item.get("note"), str) or not item["note"].strip():
                errors.append(f"{path}.note: expected non-empty string")
            elif (size := len(item["note"].encode())) > NOTE_CAP:
                errors.append(f"{path}.note: {size} B exceeds {NOTE_CAP} B cap by {size - NOTE_CAP}; "
                              "keep the current verdict, history belongs in logs")
            if item.get("updated_on") is not None and not valid_date(item["updated_on"]):
                errors.append(f"{path}.updated_on: expected null or ISO date")
            evidence = item.get("evidence", [])
            if not isinstance(evidence, list):
                errors.append(f"{path}.evidence: expected array")
                continue
            for ref_path in evidence:
                try:
                    workspace_file(root, ref_path)
                except (ValueError, TypeError) as exc:
                    errors.append(f"{path}.evidence: {exc}")
        if len(errors) > start:
            continue
        tracked, context = coverage_items(root, c)
        for item_id in sorted(tracked - set(items)):
            errors.append(f"{ref}: coverage item {item_id} has no progress entry")
        for item_id in sorted(set(items) - tracked - context):
            errors.append(f"{ref}: progress item {item_id} is not in the coverage tables")
        for path in sorted(workspace_file(root, c["coverage_current"]).parent.glob("*.md")):
            if "you_are_here" in path.read_text(encoding="utf-8"):
                errors.append(f"{path.relative_to(root.resolve())}: personal position marker in a progress course's coverage; "
                              f"position lives in {ref}")
    return errors


def page_set(ranges):
    pages = set()
    for part in ranges.split(","):
        low, _, high = part.partition("-")
        pages.update(range(int(low), int(high or low) + 1))
    return pages


def current_ids(root, course):
    """Item IDs written in the current coverage file; IDs need not share the file's name."""
    text = workspace_file(root, course["coverage_current"]).read_text(encoding="utf-8")
    return {m.group(1) for line in text.splitlines() if (m := ITEM_ROW.match(line))}


def render_status(course, progress, current):
    """Status page: full rows for items of the current coverage file, counts per module elsewhere."""
    current_module = Path(course["coverage_current"]).stem
    lines = [f"# {course['course_id']} — 当前状态", "",
             f"> 由 `{course['progress']}` 生成，请勿手改；知识点状态改 progress 文件后运行 `render --write`。", "",
             f"- 当前单元：{course['current_unit']}", f"- 下一步：{course['next_action']}", "",
             f"## 当前模块 {current_module}", "", "| ID | 状态 | 等级 | 说明 |", "|---|---|---|---|"]
    others = {}
    for item_id, item in progress["items"].items():
        if item_id in current:
            lines.append("| " + " | ".join(cell(v) for v in (item_id, PROGRESS_STATES[item["state"]], item.get("level") or "—", item["note"])) + " |")
        else:
            others.setdefault(item_id.rsplit(".", 1)[0], []).append((item_id, item["state"]))
    entry = progress.get("modules", {}).get(current_module, {})
    lines += [""] + [f"- {n}" for n in entry.get("notes", [])]
    for deck, by_status in entry.get("pages", {}).items():
        lines.append(f"- 讲义 {deck}：" + "，".join(f"{status} {len(page_set(r))} 页" for status, r in by_status.items()))
    lines += ["", "## 其他模块", ""]
    for module, entries in others.items():
        counts = "，".join(f"{label} {n}" for state, label in PROGRESS_STATES.items()
                          if (n := sum(s == state for _, s in entries)))
        untaught = [i.rsplit(".", 1)[1] for i, s in entries if s == "untaught"]
        listed = f"；未教 {'、'.join(untaught)}" if untaught and len(untaught) <= 8 else ""
        lines.append(f"- {module}：{counts}{listed}")
    lines += ["", f"其他模块的逐项说明、模块备注和课程备注见 `{course['progress']}`。"]
    return "\n".join(lines) + "\n"


def past_dates(text, on):
    """Dates written in a cell that are already behind `on`; a bare MM-DD takes the nearest year."""
    today, found = date.fromisoformat(on), set()
    for year, month, day in DATE_TOKEN.findall(text):
        nearest = None
        for candidate in ([int(year)] if year else [today.year - 1, today.year, today.year + 1]):
            try:
                value = date(candidate, int(month), int(day))
            except ValueError:
                continue
            if nearest is None or abs((value - today).days) < abs((nearest - today).days):
                nearest = value
        if nearest is not None and (today - nearest).days > DATE_GRACE_DAYS:
            found.add(nearest.isoformat())
    return sorted(found)


def advisories(root, current, on):
    """Likely drift that needs a person's judgement; reported by check without failing it."""
    notes = []
    for i, c in enumerate(current["courses"]):
        if c["status"] in ("archived", "paused"):
            continue
        if stale := past_dates(c["next_action"], on):
            notes.append(f"current.courses[{i}].next_action: names past date(s) {', '.join(stale)} "
                         f"({c['course_id']}); refresh the next step")
        if "progress" in c:
            items = load_progress(root, c)["items"]
            cov_ref = c.get("coverage_index") or c.get("coverage_current")
            if cov_ref and not items:
                notes.append(
                    f"{c['progress']}: 0 tracked items despite {cov_ref}; "
                    f"ensure coverage table column 1 uses dotted IDs with at least 3 segments "
                    f"(`<prefix>.<module>.<item>`, e.g. `rust-async.m01.k01` or `cs144.c0.s00`)"
                )
            named = [item_id for item_id, item in items.items()
                     if item["state"] != "verified" and LEVEL_IN_NOTE.search(item["note"])]
            if named:
                notes.append(f"{c['progress']}: {len(named)} item(s) name a level in the note but are not verified, "
                             f"e.g. {', '.join(named[:3])}; reconcile state or note")
    try:
        reg_text = workspace_file(root, "curriculum/registry.md").read_text(encoding="utf-8")
    except (ValueError, OSError):
        reg_statuses = {}
    else:
        reg_statuses = _parse_registry_statuses(reg_text)
    for c in current["courses"]:
        cid = c["course_id"]
        if cid in reg_statuses and reg_statuses[cid] != c["status"]:
            notes.append(
                f"curriculum/registry.md: {cid} status is {reg_statuses[cid]} "
                f"but state/current.json has {c['status']}; sync them"
            )
    return notes


def check(root, current, reviews):
    errors = publication_preflight(root, current, reviews)
    if errors:
        return errors
    expected = render(current, reviews)
    try:
        actual = workspace_file(root, "MEMORY.md").read_text(encoding="utf-8")
    except (ValueError, OSError) as exc:
        errors.append(f"MEMORY.md: {exc}")
    else:
        if actual != expected:
            errors.append("MEMORY.md differs from generated state; run render --write")
    for c in (c for c in current["courses"] if "progress" in c and c["status"] != "archived"):
        page = workspace_file(root, c["status_detail"]).read_text(encoding="utf-8")
        if page != render_status(c, load_progress(root, c), current_ids(root, c)):
            errors.append(f"{c['status_detail']}: differs from {c['progress']}; run render --write")
    return errors + budget_errors(expected, current) + journal_errors(root, current, reviews)


def tooling_resume(root, course):
    if not valid_course_id(course):
        raise ValueError("resume --mode tooling: explicit --course with a safe course ID is required")
    ref = f"curriculum/{course}/COURSE.md"
    contract = workspace_file(root, ref).read_text(encoding="utf-8")
    roles = re.findall(r"^\s*- Scheduling role:\s*`([^`]+)`(?:\s*[;；].*|\s*)$", contract, re.MULTILINE)
    if roles != ["tooling"]:
        raise ValueError(f"{ref}: contract must explicitly declare Scheduling role: `tooling`")
    return {"mode": "tooling", "course_id": course, "materials": {"contract": ref},
            "read_next": ["system/PROTOCOL.md §2.1", ref],
            "review_policy": "不加载全局状态或复习队列；按契约直读例外完整读取课程契约。",
            "boundary": "只读导航；已核对契约角色，不代表课程教学、任务完成或掌握验收。"}


def deadline_view(root):
    """The generated deadline view when it is a workspace file; absent or unsafe means no pointer, not an error."""
    try:
        workspace_file(root, DEADLINES_VIEW)
    except ValueError:
        return None
    return DEADLINES_VIEW


def resume(current, reviews, course=None, mode="continuing", on=None, carriers=(), *, root=ROOT):
    """Navigate validated state; only an explicit new session allocates reviews."""
    if mode not in ("new", "continuing", "maintenance"):
        raise ValueError("resume.mode: expected new, continuing or maintenance; tooling uses its direct contract route")
    selected = current["focus_course"] if course is None else course
    if selected is None:
        return {"mode": mode, "course_id": None, "status": "no-courses",
                "next_step": "尚未注册课程；请先接入一门自己的课程，或从 curriculum/examples/ 参照示例。",
                "global_objective_note": {"label": "全局旁注", "text": current["objective"]},
                "boundary": "只读导航，不执行课程教学、复习或掌握验收，不写焦点或计数。"}
    if not valid_course_id(selected):
        raise ValueError("resume.course: expected a safe course ID")
    focus = next((c for c in current["courses"] if c["course_id"] == selected), None)
    if focus is None:
        raise ValueError(f"resume.course: unknown course: {selected}")
    if focus["role"] == "tooling":
        return {"mode": mode, "course_id": selected,
                "route": f"python3 scripts/learning_state.py resume --mode tooling --course {selected}",
                "review_policy": "tooling 使用契约直读例外；本次未分配复习。"}
    result = {"mode": mode, "course_id": selected,
              "current_unit": focus["current_unit"], "next_action": focus["next_action"],
              "materials": {k: focus[k] for k in COURSE_REFS if k in focus},
              "global_objective_note": {"label": "全局旁注，不替代所选课程主线", "text": current["objective"]},
              "boundary": "只读导航与恢复材料，不执行课程教学、复习或掌握验收，不写焦点或计数。"}
    if focus["status"] == "paused":
        result["paused"] = {
            "note": "该课暂停中，复习项已冻结。复课时先把 status 改回 active，再做一次重入诊断并据此重排冻结项，不逐项补做。",
            "frozen_review_ids": [r["review_id"] for r in reviews["items"]
                                  if r["lifecycle"] == "open" and r["course"] == selected]}
    for ref in result["materials"].values():
        workspace_file(root, ref)
    if mode != "maintenance" and (view := deadline_view(root)):
        result["deadlines"] = {"view": view,
                               "note": "本地生成的作业截止视图；只反映线上或已登记状态，说某项未交之前先现查。"}
    if mode == "new":
        on = on or datetime.now(ZoneInfo(current["timezone"])).date().isoformat()
        result["review_plan"] = plan(current | {"focus_course": selected}, reviews, on, carriers)
        result["review_policy"] = "显式新会话：只从所选课程的到期项选题，别课的留给该课下一场；同一会话不重复分配。"
    elif mode == "continuing":
        result["review_policy"] = "只读导航，不排复习；续场沿用原会话日志。"
    else:
        result["review_policy"] = "系统维护会话：不选复习、不增加学习计数。"
    return result


# Writers edit the parsed state in memory, validate it with the same checks as `check`,
# then write state and regenerated views together; on any error nothing is written.

def publish(root, current, reviews, on, overrides=None, reviews_changed=False):
    """Validate edited state, then write it with regenerated views. Returns (errors, MEMORY bytes).

    Files are replaced one by one, not as a transaction across files.
    """
    overrides = overrides or {}
    current["view_date"] = on
    errors = publication_preflight(root, current, reviews, overrides)
    if errors:
        return errors, None
    output = render(current, reviews)
    if errors := budget_errors(output, current):
        return errors, None
    progress = {c["course_id"]: overrides.get(c["course_id"]) or load_progress(root, c)
                for c in current["courses"] if "progress" in c and c["status"] != "archived"}
    pages = {c["status_detail"]: render_status(c, progress[c["course_id"]], current_ids(root, c))
             for c in current["courses"] if c["course_id"] in progress}
    for c in current["courses"]:
        if c["course_id"] in overrides:
            write_json(root / c["progress"], overrides[c["course_id"]])
    if reviews_changed:
        write_json(root / "state/reviews.json", reviews)
    write_json(root / "state/current.json", current)
    write_text(root / "MEMORY.md", output)
    for ref, page in pages.items():
        write_text(root / ref, page)
    return [], len(output.encode())


def course_of(current, course_id):
    course = next((c for c in current["courses"] if c["course_id"] == course_id), None)
    if course is None:
        raise ValueError(f"unknown course: {course_id}")
    return course


def review_of(reviews, review_id):
    review = next((r for r in reviews["items"] if r["review_id"] == review_id), None)
    if review is None:
        raise ValueError(f"unknown review: {review_id}")
    return review


def iso(value):
    return value.isoformat() if value is not None else None


def parse_at(value):
    """A timezone-aware ISO datetime, or None. Accepts trailing 'Z' on Python 3.9+."""
    try:
        moment = parse_iso_datetime(value)
    except (TypeError, ValueError):
        return None
    return moment if moment.tzinfo is not None else None


def read_jsonl(root, ref):
    """(line number, record) pairs and parse errors of an append-only journal; a missing journal is empty."""
    path = workspace_file(root, ref, allow_missing=True)
    if not path.exists():
        return [], []
    records, errors = [], []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except ValueError as exc:
            errors.append(f"{ref}:{number}: {exc}")
            continue
        if isinstance(record, dict):
            records.append((number, record))
        else:
            errors.append(f"{ref}:{number}: expected object")
    return records, errors


def append_jsonl(root, ref, record):
    with workspace_file(root, ref, allow_missing=True).open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")


def attempt_errors(root, current, reviews, record, where, items_cache):
    """Field errors of one attempt; its target must be a progress item or review_id/criterion_id of its course."""
    errors = []

    def bad(field, message):
        errors.append(f"{where}.{field}: {message}")

    course = next((c for c in current["courses"] if c["course_id"] == record.get("course")), None)
    if not valid_date(record.get("on")):
        bad("on", "expected ISO date YYYY-MM-DD")
    if course is None:
        bad("course", "unknown course")
    for field, allowed in (("condition", CONDITIONS), ("support", SUPPORT), ("result", RESULTS)):
        if record.get(field) not in allowed:
            bad(field, "expected one of " + ", ".join(allowed))
    target = record.get("target")
    if not isinstance(target, str) or not target.strip():
        bad("target", "expected non-empty string")
    elif course is not None:
        review_id, slash, _ = target.partition("/")
        if slash:
            if not any(r["review_id"] == review_id and r["course"] == course["course_id"] for r in reviews["items"]):
                bad("target", f"no review {review_id} in {course['course_id']}")
        elif "progress" in course:
            if course["course_id"] not in items_cache:
                items_cache[course["course_id"]] = load_progress(root, course).get("items", {})
            if target not in items_cache[course["course_id"]]:
                bad("target", f"not an item of {course['progress']}")
    if not isinstance(record.get("log"), str):
        bad("log", "expected a workspace path")
    else:
        try:
            workspace_file(root, record["log"])
        except ValueError as exc:
            bad("log", str(exc))
    flagged, found = record.get("flagged"), record.get("self_found")
    if (flagged is None) != (found is None):
        bad("flagged", "flagged and self_found go together")
    elif flagged is not None and not (type(flagged) is int and type(found) is int and 0 <= found <= flagged):
        bad("self_found", "expected integers with 0 <= self_found <= flagged")
    if "session" in record and not (isinstance(record["session"], str) and record["session"]):
        bad("session", "expected a session id")
    return errors


def session_errors(root, current, records):
    """Order and field errors of the session journal: start, optional tier changes, end."""
    errors, last, ended = [], {}, set()
    courses = {c["course_id"] for c in current["courses"]}
    for number, event in records:
        where = f"{SESSIONS}:{number}"
        sid, kind, moment = event.get("session_id"), event.get("event"), parse_at(event.get("at"))
        if not isinstance(sid, str) or not sid:
            errors.append(f"{where}.session_id: expected a session id")
            continue
        if moment is None:
            errors.append(f"{where}.at: expected ISO datetime with UTC offset")
            continue
        if kind == "start":
            if sid in last:
                errors.append(f"{where}: session {sid} started twice")
                continue
            if event.get("course") not in courses:
                errors.append(f"{where}.course: unknown course")
            if event.get("tier") not in TIERS:
                errors.append(f"{where}.tier: expected one of " + ", ".join(TIERS))
            if "kind" in event and event.get("kind") not in SESSION_KINDS:
                errors.append(f"{where}.kind: expected one of " + ", ".join(SESSION_KINDS))
            last[sid] = moment
            continue
        if kind not in ("tier", "end"):
            errors.append(f"{where}.event: expected start, tier or end")
            continue
        if sid not in last:
            errors.append(f"{where}: unknown session {sid}")
            continue
        if sid in ended:
            errors.append(f"{where}: session {sid} already ended")
            continue
        if moment < last[sid]:
            errors.append(f"{where}.at: earlier than the previous event of {sid}")
        last[sid] = moment
        if kind == "tier" and event.get("tier") not in TIERS:
            errors.append(f"{where}.tier: expected one of " + ", ".join(TIERS))
        if kind == "end":
            ended.add(sid)
            try:
                workspace_file(root, event["log"] if isinstance(event.get("log"), str) else "")
            except ValueError as exc:
                errors.append(f"{where}.log: {exc}")
    return errors


def journal_errors(root, current, reviews):
    """Errors in the attempt and session journals; a missing journal only means no records yet."""
    try:
        attempts, errors = read_jsonl(root, ATTEMPTS)
        sessions, session_parse = read_jsonl(root, SESSIONS)
    except ValueError as exc:
        return [str(exc)]
    cache = {}
    for number, record in attempts:
        errors += attempt_errors(root, current, reviews, record, f"{ATTEMPTS}:{number}", cache)
    return errors + session_parse + session_errors(root, current, sessions)


def session_minutes(records, keep):
    """Minutes per tier and per course over ended sessions; a tier change splits a session."""
    sessions = {}
    for _, event in records:
        moment, sid = parse_at(event.get("at")), event.get("session_id")
        if moment is None:
            continue
        if event.get("event") == "start":
            sessions[sid] = {"course": event.get("course"), "segments": [(moment, event.get("tier"))], "end": None}
        elif sid in sessions and event.get("event") == "tier":
            sessions[sid]["segments"].append((moment, event.get("tier")))
        elif sid in sessions and event.get("event") == "end":
            sessions[sid]["end"] = moment
    by_tier, by_course, still_open, ended = Counter(), Counter(), [], 0
    for sid, s in sessions.items():
        if not keep(s["course"], s["segments"][0][0].date().isoformat()):
            continue
        if s["end"] is None:
            still_open.append(sid)
            continue
        ended += 1
        bounds = s["segments"] + [(s["end"], None)]
        for (begin, tier), (finish, _) in zip(bounds, bounds[1:]):
            minutes = (finish - begin).total_seconds() / 60
            by_tier[tier] += minutes
            by_course[s["course"]] += minutes
    return {"ended": ended, "open": still_open,
            "minutes_by_tier": {k: round(v) for k, v in by_tier.items()},
            "minutes_by_course": {k: round(v) for k, v in by_course.items()}}


def journal_metrics(root, since=None, course=None):
    """Counts from the journals; each rate comes with its counts so small samples stay visible."""
    def keep(record_course, day):
        return (course is None or record_course == course) and (since is None or (day or "") >= since)

    attempts = [r for _, r in read_jsonl(root, ATTEMPTS)[0]
                if keep(r.get("course"), r.get("on")) and r.get("condition") in CONDITIONS
                and r.get("support") in SUPPORT and r.get("result") in RESULTS]
    by_condition = {}
    for r in attempts:
        bucket = by_condition.setdefault(r["condition"], {"n": 0, "correct_unaided": 0, "correct_with_support": 0,
                                                          "slip": 0, "wrong": 0})
        bucket["n"] += 1
        if r["result"] == "correct":
            bucket["correct_unaided" if r["support"] == "none" else "correct_with_support"] += 1
        else:
            bucket[r["result"]] += 1
    cold = by_condition.get("cold")
    flagged = sum(r.get("flagged") or 0 for r in attempts)
    failures = Counter(r["target"] for r in attempts if r["condition"] == "cold" and r["result"] == "wrong")
    return {"attempts": {
                "total": len(attempts), "by_condition": by_condition,
                "cold_unaided_pass_rate": round(cold["correct_unaided"] / cold["n"], 2) if cold else None,
                "slip_share": round(sum(r["result"] == "slip" for r in attempts) / len(attempts), 2) if attempts else None,
                "self_found_rate": round(sum(r.get("self_found") or 0 for r in attempts) / flagged, 2) if flagged else None,
                "repeated_cold_failures": {t: n for t, n in sorted(failures.items()) if n >= 2}},
            "sessions": session_minutes(read_jsonl(root, SESSIONS)[0], keep)}


def deadline_summary(root, now):
    """Owed assignments from materials/deadlines.json split at `now`.

    Distinguishes an unconfigured workspace (`configured: false`) from a broken file (`configured: true`).
    """
    raw_path = Path(root) / DEADLINE_SNAPSHOT
    if not raw_path.exists() and not raw_path.is_symlink():
        return {"available": False, "configured": False}
    try:
        snapshot = read_json(workspace_file(root, DEADLINE_SNAPSHOT))
        horizon, upcoming, overdue = now + timedelta(days=PANEL_DAYS), [], 0
        for owed in snapshot["owed"]:
            due = parse_iso_datetime(owed["due_at"])
            if due.tzinfo is None:
                due = due.replace(tzinfo=now.tzinfo)
            if due < now:
                overdue += 1
            elif due <= horizon:
                upcoming.append({k: owed[k] for k in ("due_at", "course", "name")})
        courses = snapshot.get("courses") or {}
        failed = sorted(cid for cid, entry in courses.items() if isinstance(entry, dict) and entry.get("status") != "ok")
        result = {"available": True, "configured": True, "checked_at": snapshot["checked_at"],
                  "upcoming": upcoming, "overdue": overdue, "failed_courses": failed, "view": DEADLINES_VIEW}
        if snapshot.get("source"):
            result["source"] = snapshot["source"]
        return result
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        return {"available": False, "configured": True, "reason": f"{type(exc).__name__}: {str(exc)[:160]}"}


def prepared_summary(root, current, course_ids):
    """Prereq briefings and prep packs left under output/prep/<course>/ (generated, untracked); unreadable ones are skipped."""
    zone, found = ZoneInfo(current["timezone"]), {}
    for course_id in course_ids:
        entry = {}
        for key, name in (("prereq", "prereq.html"), ("pack", "pack.md")):
            try:
                path = workspace_file(root, f"{PREP_DIR}/{course_id}/{name}")
                entry[key] = datetime.fromtimestamp(path.stat().st_mtime, zone).isoformat(timespec="minutes")
                if key == "pack":
                    with path.open(encoding="utf-8", errors="replace") as handle:
                        entry["pack_basis"] = handle.readline().strip()[:160]
            except (ValueError, OSError):
                continue
        if entry:
            found[course_id] = entry
    return found


def panel(root, current, reviews, now):
    """Read-only facts for the start and close panels; the tutor adds tasks or candidates (system/*-panel.html)."""
    selection = plan(current, reviews, now.date().isoformat())
    paused = paused_courses(current)
    states = Counter()
    for c in current["courses"]:
        if "progress" in c and c["course_id"] not in paused and c["status"] != "archived":
            states.update(item["state"] for item in load_progress(root, c)["items"].values())
    sessions = read_jsonl(root, SESSIONS)[0]
    week_start = (now.date() - timedelta(days=6)).isoformat()
    owner, last_tier = {}, {}
    for _, event in sessions:
        if event.get("event") == "start" and event.get("kind") != "practice":
            owner[event.get("session_id")] = event.get("course")
        if event.get("event") in ("start", "tier") and event.get("session_id") in owner:
            last_tier[owner[event["session_id"]]] = event.get("tier")
    active = [c for c in current["courses"] if c["status"] not in ("paused", "archived") and c["role"] != "tooling"]
    return {"as_of": now.isoformat(timespec="minutes"), "focus_course": current["focus_course"],
            "deadlines": deadline_summary(root, now),
            "queue": {k: selection["counts"][k] for k in ("open", "overdue", "frozen")},
            "review_head": [r["review_id"] for r in selection["selected_questions"]],
            "due_by_course": selection["due_by_course"],
            "items": {"taught": states["taught"], "verified": states["verified"]},
            "week_minutes_by_tier": session_minutes(sessions, lambda _course, day: day >= week_start)["minutes_by_tier"],
            "last_tier": last_tier,
            "courses": [{"course_id": c["course_id"], "role": c["role"], "next_action": c["next_action"]} for c in active],
            "prepared": prepared_summary(root, current, [c["course_id"] for c in active]),
            "paused": sorted(paused)}


PANEL_TIERS_TEXT = (
    ("light", "轻", "低注意力", "回放已学动画、事实类快问、预览地图；答错不记失败"),
    ("standard", "常", "中等注意力", "首讲加讲后应用；作业自做、先报错误处数"),
    ("deep", "深", "高注意力", "做题会话（默认档）：冷测、自己推导、限时模拟、迁移题；唯一可验证掌握与关闭复习项"),
    ("delegate", "托管", "不占注意力", "教师独自备课、整理资料、排版；不产生学习记录"),
)


def format_panel_text(facts):
    """Render panel facts as numbered plain-text options for terminal/CLI agents."""
    focus = facts.get("focus_course")
    default_tier = (facts.get("last_tier") or {}).get(focus) or "standard"
    lines = [
        f"开场面板（{facts['as_of']}）",
        f"当前焦点：{focus or '无（尚未注册课程）'}",
        "",
    ]
    dl = facts.get("deadlines") or {}
    if dl.get("configured"):
        lines.append("【近期截止】")
        if not dl.get("available"):
            lines.append(f"- 截止数据暂时不可读（{dl.get('reason', 'unknown')}）")
        else:
            source = f"（来源：{dl['source']}）" if dl.get("source") else ""
            lines.append(f"- 检查时间：{dl.get('checked_at', '')}{source}")
            for item in dl.get("upcoming") or []:
                lines.append(f"  · {item['due_at']}  [{item['course']}] {item['name']}")
            if not (dl.get("upcoming") or []):
                lines.append("  · 未来 14 天无未交截止")
            if dl.get("overdue"):
                lines.append(f"  · 已过截止待核：{dl['overdue']} 项")
            if dl.get("failed_courses"):
                lines.append(f"  · 抓取失败课程：{', '.join(dl['failed_courses'])}")
        lines.append("")
    lines.append("【注意力档位（选一项）】")
    for idx, (key, label, cost, desc) in enumerate(PANEL_TIERS_TEXT, 1):
        mark = " [默认]" if key == default_tier else ""
        lines.append(f"{idx}. {label}（{cost}）{mark}：{desc}")
    lines.append("")
    lines.append("【课程与下一步】")
    courses = facts.get("courses") or []
    due_by_course = facts.get("due_by_course") or {}
    prepared = facts.get("prepared") or {}
    if not courses:
        lines.append("- 尚未注册课程。可运行 `python3 scripts/learning_state.py course-add <id> --role primary --scaffold`。")
    else:
        for idx, c in enumerate(courses, 1):
            cid = c["course_id"]
            tags = []
            if cid == focus:
                tags.append("焦点")
            if due_by_course.get(cid):
                tags.append(f"待做题 {due_by_course[cid]} 项")
            prep = prepared.get(cid) or {}
            if prep.get("prereq"):
                tags.append("有前置串讲")
            if prep.get("pack"):
                tags.append("有备课包")
            suffix = f" [{' / '.join(tags)}]" if tags else ""
            lines.append(f"{idx}. {cid}（{c['role']}）{suffix} — 下一步：{c['next_action']}")
    q = facts.get("queue") or {}
    lines.append("")
    lines.append(
        f"复习队列：开放 {q.get('open', 0)} 项（逾期 {q.get('overdue', 0)}，冻结 {q.get('frozen', 0)}）"
    )
    if facts.get("paused"):
        lines.append(f"暂停课程：{', '.join(facts['paused'])}")
    example_course = focus or "<课程 ID>"
    lines.append(f"回复档位编号/名称和课程名即可开始（例：“2，{example_course}”）。")
    return "\n".join(lines) + "\n"


def render_panel_html(root, kind, facts, extra=None):
    """Safely inject panel JSON into system/{start,close}-panel.html (escaping </script>)."""
    template_ref = f"system/{kind}-panel.html"
    template_path = Path(root) / template_ref
    if not template_path.is_file():
        template_path = ROOT / template_ref
    if not template_path.is_file():
        raise ValueError(f"panel template not found: {template_ref}")
    template = template_path.read_text(encoding="utf-8")
    marker = "/*DATA*/null"
    if template.count(marker) != 1:
        raise ValueError(f"{template_ref}: expected exactly one {marker} placeholder")
    payload = dict(facts)
    if kind == "start":
        focus = payload.get("focus_course")
        payload.setdefault("default_tier", (payload.get("last_tier") or {}).get(focus) or "standard")
        if "tasks" not in payload:
            courses = payload.get("courses") or []
            focus_entry = next((c for c in courses if c["course_id"] == focus), courses[0] if courses else None)
            next_text = f"{focus_entry['course_id']}：{focus_entry['next_action']}" if focus_entry else "先接入第一门课程"
            payload["tasks"] = {
                "light": [f"预览地图 / 轻量快问（{next_text}）"],
                "standard": [f"继续主线（{next_text}）"],
                "deep": [f"冷测或独立迁移（{next_text}）"],
                "delegate": ["由教师整理资料、出模拟卷或更新清单"],
            }
    else:
        if "candidates" not in payload:
            payload["candidates"] = [
                {"course": c["course_id"], "course_id": c["course_id"], "label": c["next_action"], "kind": "lecture"}
                for c in (payload.get("courses") or [])
            ]
    if extra is not None:
        if not isinstance(extra, dict):
            raise ValueError("--extra-json must decode to a JSON object")
        payload.update(extra)
    serialized = json.dumps(payload, ensure_ascii=False)
    serialized = serialized.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return template.replace(marker, serialized, 1)


def _safe_output_path(root, out_ref):
    relative = Path(out_ref)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"--out must be a workspace-relative path without '..': {out_ref}")
    root_resolved = Path(root).resolve()
    target = (root_resolved / relative).resolve()
    if not target.is_relative_to(root_resolved):
        raise ValueError(f"--out escapes workspace: {out_ref}")
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def criteria_from(texts):
    criteria = []
    for text in texts:
        criterion_id, sep, target = text.partition("=")
        if not sep or not criterion_id.strip() or not target.strip():
            raise ValueError(f"--criterion expects ID=TARGET: {text}")
        criteria.append({"criterion_id": criterion_id.strip(), "target": target.strip()})
    if not criteria:
        raise ValueError("give at least one --criterion ID=TARGET")
    return criteria


def frozen_guard(command, course):
    if course["status"] in ("paused", "archived"):
        raise ValueError(f"{command}: {course['course_id']} is {course['status']}; its reviews are frozen (PROTOCOL §9)")


def write_course(current, args):
    course = course_of(current, args.course_id)
    cells = {field: getattr(args, flag) for flag, field in COURSE_CELLS.items() if getattr(args, flag) is not None}
    meta = {}
    if getattr(args, "status", None) is not None:
        meta["status"] = args.status
    if getattr(args, "role", None) is not None:
        meta["role"] = args.role
    if not cells and not meta and not args.focus:
        raise ValueError("course: give --unit, --summary, --next, --status, --role or --focus")
    resulting_status = meta.get("status", course["status"])
    if args.focus and resulting_status in ("paused", "archived"):
        raise ValueError(f"course: {args.course_id} is {resulting_status}; change its status first (PROTOCOL §9)")
    course.update(cells)
    course.update(meta)
    if "role" in meta:
        if meta["role"] in ("primary", "secondary"):
            current["cadence"].setdefault(
                args.course_id,
                {"used": 0, "quota": 2 if meta["role"] == "primary" else 1},
            )
        else:
            current["cadence"].pop(args.course_id, None)
    if args.focus:
        current["focus_course"] = args.course_id
    updated = sorted(list(cells) + list(meta)) + (["focus_course"] if args.focus else [])
    return {"course": args.course_id, "updated": updated}


def write_course_add(root, current, args, on):
    """Register a new course from scratch (--scaffold), an existing contract, or a bundled example (--from-example)."""
    root = Path(root)
    cid = args.course_id
    if not valid_course_id(cid) or cid in ("templates", "examples"):
        raise ValueError(f"course-add: invalid or reserved course ID: {cid!r}")
    if any(c["course_id"] == cid for c in current["courses"]):
        raise ValueError(f"course-add: course already registered: {cid}")
    if args.role in ("primary", "secondary") and any(c["role"] == args.role for c in current["courses"]):
        raise ValueError(f"course-add: a {args.role} course already exists; change its role first")
    if args.scaffold and args.from_example:
        raise ValueError("course-add: --scaffold and --from-example cannot be combined")
    src_example = None
    if args.from_example:
        if not valid_course_id(args.from_example):
            raise ValueError(f"course-add: invalid --from-example ID: {args.from_example!r}")
        src_example = root / "curriculum/examples" / args.from_example
        if not (src_example / "COURSE.md").is_file():
            src_example = ROOT / "curriculum/examples" / args.from_example
        if not (src_example / "COURSE.md").is_file():
            raise ValueError(f"course-add: unknown example course: {args.from_example}")
    contract_ref = f"curriculum/{cid}/COURSE.md"
    course_dir = root / "curriculum" / cid
    if not args.scaffold and not args.from_example and not (root / contract_ref).is_file():
        raise ValueError(
            f"course-add: {contract_ref} not found; pass --scaffold to create a starter contract or --from-example <id>"
        )
    if args.from_example and course_dir.exists() and not (course_dir / "COURSE.md").is_file():
        raise ValueError(f"course-add: curriculum/{cid} already exists without COURSE.md")
    status = args.status
    if status is None:
        if args.from_example:
            status = "ready" if args.role in ("tooling", "independent", "semester") else "active"
        else:
            status = "ready" if args.role == "tooling" else "onboarding"

    # Record every created directory/tree and written file so publish() failure restores disk cleanly.
    saved_files, created_trees, created_dirs = {}, [], []

    def ensure_dir(path):
        missing = []
        cur = path
        while cur != root and not cur.exists():
            missing.append(cur)
            cur = cur.parent
        if missing:
            path.mkdir(parents=True, exist_ok=True)
            created_dirs.extend(reversed(missing))

    def track_file(path):
        if path not in saved_files:
            saved_files[path] = path.read_text(encoding="utf-8") if path.is_file() else None

    def rollback():
        for path, previous in reversed(list(saved_files.items())):
            if previous is None:
                path.unlink(missing_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                write_text(path, previous)
        for tree in reversed(created_trees):
            if tree.exists():
                shutil.rmtree(tree, ignore_errors=True)
        for directory in reversed(created_dirs):
            try:
                directory.rmdir()
            except OSError:
                pass

    try:
        if args.from_example:
            copied = False
            if not course_dir.exists():
                ensure_dir(course_dir.parent)
                shutil.copytree(src_example, course_dir)
                created_trees.append(course_dir)
                copied = True
            sources_path = course_dir / "sources.json"
            if sources_path.is_file():
                manifest = read_json(sources_path)
                if manifest.get("course_id") != cid:
                    if not copied:
                        track_file(sources_path)
                    manifest["course_id"] = cid
                    write_json(sources_path, manifest)
        elif args.scaffold:
            ensure_dir(course_dir)
            contract_path = root / contract_ref
            if not contract_path.exists():
                tmpl = root / "curriculum/templates/COURSE.md"
                if tmpl.is_file():
                    body = tmpl.read_text(encoding="utf-8")
                    body = body.replace("<Course Name>", args.title or cid)
                    body = body.replace("<course-id>", cid)
                    body = body.replace("<role>", args.role)
                    body = body.replace("<status>", status)
                else:
                    body = (
                        f"# {args.title or cid}\n\n"
                        f"## Identity\n\n"
                        f"- Course ID: `{cid}`\n"
                        f"- Scheduling role: `{args.role}`\n"
                        f"- Contract state: {status}\n"
                        f"- Local materials: `materials/{cid}/`\n"
                    )
                track_file(contract_path)
                write_text(contract_path, body)
            sources_path = course_dir / "sources.json"
            if not sources_path.exists():
                track_file(sources_path)
                write_json(sources_path, {
                    "schema": 1,
                    "course_id": cid,
                    "updated_at": f"{on}T00:00:00Z",
                    "platform": None,
                    "channels": {},
                    "items": [],
                })
        contract_text = (root / contract_ref).read_text(encoding="utf-8")
        parsed_title, _, materials = _parse_contract_meta(contract_text, cid)
        title = args.title or parsed_title
        entry = {
            "course_id": cid,
            "role": args.role,
            "status": status,
            "current_unit": args.unit or ("工具能力清单" if args.role == "tooling" else "待起点诊断"),
            "mastery_summary": args.summary or "新接入课程，尚未记录学习证据",
            "next_action": args.next or ("按需开启短会话完成工具清单验收" if args.role == "tooling"
                                         else "按 course-onboarding 核验官方来源并完成起点诊断"),
            "contract": contract_ref,
        }
        overrides = {}
        if args.role == "tooling":
            entry["confirmed_note_count"] = 0
        else:
            evidence_ref = f"learning-log/{cid}/evidence.md"
            ev_path = root / evidence_ref
            ensure_dir(ev_path.parent)
            if not ev_path.exists():
                track_file(ev_path)
                write_text(ev_path, f"# {cid} Evidence Index\n\n")
            entry["evidence"] = evidence_ref
        if args.with_baseline or (args.from_example == "engineering-workflow" and args.role == "independent"):
            details_ref = f"state/details/{cid}.md"
            det_path = root / details_ref
            ensure_dir(det_path.parent)
            if not det_path.exists():
                track_file(det_path)
                write_text(det_path, f"# {cid} — 能力轨道状态\n\n- Baseline: `pending`\n")
            entry["details"] = details_ref
            entry["baseline"] = "pending"
            entry["consecutive_coding_sessions_without_evidence"] = 0
        cov_dir = course_dir / "coverage"
        if (cov_dir / "index.md").is_file():
            module_files = sorted(p for p in cov_dir.glob("*.md") if p.name != "index.md")
            if module_files:
                first_mod = module_files[0]
                if not args.unit:
                    entry["current_unit"] = first_mod.stem
                entry["coverage_index"] = f"curriculum/{cid}/coverage/index.md"
                entry["coverage_current"] = f"curriculum/{cid}/coverage/{first_mod.name}"
                entry["status_detail"] = f"state/details/{cid}-status.md"
                entry["progress"] = f"state/progress/{cid}.json"
                progress = _build_initial_progress(root, entry)
                overrides[cid] = progress
                prog_path = root / entry["progress"]
                stat_path = root / entry["status_detail"]
                ensure_dir(prog_path.parent)
                ensure_dir(stat_path.parent)
                track_file(prog_path)
                track_file(stat_path)
                write_json(prog_path, progress)
                write_text(stat_path, render_status(entry, progress, current_ids(root, entry)))
        current["courses"].append(entry)
        if args.role in ("primary", "secondary"):
            current["cadence"][cid] = {"used": 0, "quota": 2 if args.role == "primary" else 1}
        if args.focus or current["focus_course"] is None:
            current["focus_course"] = cid
        reg_path = root / "curriculum/registry.md"
        ensure_dir(reg_path.parent)
        track_file(reg_path)
        _ensure_registry_row(root, cid, title, contract_ref, materials, status)
    except Exception:
        rollback()
        raise
    return overrides, {"course": cid, "role": args.role, "status": status, "focus_course": current["focus_course"]}, rollback


def write_item(root, current, args, on):
    course = course_of(current, args.course_id)
    if "progress" not in course:
        raise ValueError(f"item: {args.course_id} has no progress file")
    progress = load_progress(root, course)
    item = progress.get("items", {}).get(args.item_id) if isinstance(progress.get("items"), dict) else None
    if item is None:
        raise ValueError(f"item: {args.item_id} is not in {course['progress']}; items come from the coverage tables")
    item.update(state=args.state, note=args.note, updated_on=on)
    if args.level is not None:
        item["level"] = None if args.level == "none" else args.level
    evidence = item.setdefault("evidence", [])
    evidence += [ref for ref in args.evidence if ref not in evidence]
    return {args.course_id: progress}, {"item": args.item_id, "state": item["state"], "level": item.get("level")}


def write_progress_sync(root, current, args):
    """Add new non-context coverage items as untaught; report orphaned items without silently deleting evidence."""
    course = course_of(current, args.course_id)
    if "progress" not in course or "coverage_current" not in course:
        raise ValueError(f"progress-sync: {args.course_id} has no progress/coverage configuration")
    progress = load_progress(root, course)
    items = progress.get("items")
    if not isinstance(items, dict):
        raise ValueError(f"progress-sync: {course['progress']}: expected items object")
    tracked, context = coverage_items(root, course)
    added = sorted(tracked - set(items))
    orphaned = sorted(set(items) - tracked - context)
    if orphaned:
        return None, {
            "ok": False,
            "course": args.course_id,
            "added_pending": added,
            "orphaned": orphaned,
            "errors": [
                f"{course['progress']}: {len(orphaned)} orphaned progress item(s) not in coverage tables "
                f"({', '.join(orphaned)}); not deleted automatically so evidence is preserved"
            ],
        }
    for item_id in added:
        items[item_id] = {"state": "untaught", "level": None, "updated_on": None, "note": "未教", "evidence": []}
    progress["items"] = {k: items[k] for k in sorted(items)}
    return {args.course_id: progress}, {"course": args.course_id, "added": added, "orphaned": [], "total_items": len(items)}


def write_review_add(current, reviews, args, on):
    course = course_of(current, args.course)
    frozen_guard("review-add", course)
    criteria = criteria_from(args.criterion)
    if args.merge:
        review = review_of(reviews, args.review_id)
        if review["lifecycle"] != "open" or review["course"] != args.course:
            raise ValueError(f"review-add --merge: {args.review_id} is not an open review of {args.course}")
        taken = {c["criterion_id"] for c in review["remaining_criteria"]}
        if clash := [c["criterion_id"] for c in criteria if c["criterion_id"] in taken]:
            raise ValueError(f"review-add --merge: criteria already open: {', '.join(clash)}")
        review["remaining_criteria"] += criteria
        if args.priority is not None and PRIORITY[args.priority] < PRIORITY[review["priority"]]:
            review["priority"] = args.priority
        if args.kind is not None and KIND[args.kind] < KIND[review["kind"]]:
            review["kind"] = args.kind
        due = iso(args.due)
        if due is not None and due < review["due_on"]:
            review["due_on"] = due
            if review["first_due_on"] is not None and review["first_due_on"] > due:
                review["first_due_on"] = due
        review["next_criterion_id"] = review.get("next_criterion_id") or review["remaining_criteria"][0]["criterion_id"]
        if args.evidence not in review["evidence_paths"]:
            review["evidence_paths"].append(args.evidence)
        review["last_evidence_on"] = max(review["last_evidence_on"], on)
        review["context"] = f"{review['context']}；{on}：{args.context}"
        return {"review_id": args.review_id, "merged": [c["criterion_id"] for c in criteria], "due_on": review["due_on"]}
    open_here = [r["review_id"] for r in reviews["items"] if r["course"] == args.course and r["lifecycle"] == "open"]
    if len(open_here) >= REVIEW_CAP:
        raise ValueError(f"review-add: {args.course} already has {len(open_here)} open reviews (cap {REVIEW_CAP}); "
                         f"merge with --merge into one of: {', '.join(open_here[:6])}")
    missing = [flag for flag, value in (("--target", args.target), ("--kind", args.kind),
                                        ("--priority", args.priority), ("--due", args.due)) if value is None]
    if missing:
        raise ValueError("review-add: a new review needs " + ", ".join(missing))
    due = iso(args.due)
    if due < on:
        raise ValueError("review-add: --due is before the evidence date")
    reviews["items"].append({
        "review_id": args.review_id, "course": args.course, "target": args.target, "kind": args.kind,
        "priority": args.priority, "lifecycle": "open", "due_on": due, "first_due_on": due, "defer_count": 0,
        "deferrals": [], "evidence_paths": [args.evidence], "last_evidence_on": on, "context": args.context,
        "remaining_criteria": criteria, "delegated_criteria": [], "next_criterion_id": criteria[0]["criterion_id"],
        "mode": args.mode, "carrier": args.carrier, "must_next_session": False})
    return {"review_id": args.review_id, "opened": True, "due_on": due}


def write_review_settle(current, reviews, args, on):
    review = review_of(reviews, args.review_id)
    if review["lifecycle"] != "open":
        raise ValueError(f"review-settle: {args.review_id} is not open")
    frozen_guard("review-settle", course_of(current, review["course"]))
    ids = [c["criterion_id"] for c in review["remaining_criteria"]]
    if args.criterion_id not in ids:
        raise ValueError(f"review-settle: {args.criterion_id} is not a remaining criterion of {args.review_id}: {', '.join(ids)}")
    remaining = [c for c in review["remaining_criteria"] if not (args.close and c["criterion_id"] == args.criterion_id)]
    next_due = iso(args.next_due)
    if remaining and next_due is None:
        raise ValueError("review-settle: criteria remain, give --next-due for the next cycle")
    if not remaining and next_due is not None:
        raise ValueError("review-settle: closing the last criterion completes the review; drop --next-due")
    if next_due is not None and next_due < on:
        raise ValueError("review-settle: --next-due is before the attempt date")
    review["remaining_criteria"] = remaining
    if remaining:
        # A settled attempt starts a new cycle (state/README.md, step 3).
        review.update(due_on=next_due, first_due_on=next_due, defer_count=0, deferrals=[], must_next_session=False,
                      next_criterion_id=remaining[0]["criterion_id"] if args.close else args.criterion_id)
    else:
        review.update(lifecycle="completed", next_criterion_id=None, must_next_session=False)
    for field in ("kind", "priority", "context"):
        if getattr(args, field) is not None:
            review[field] = getattr(args, field)
    if args.evidence not in review["evidence_paths"]:
        review["evidence_paths"].append(args.evidence)
    review["last_evidence_on"] = max(review["last_evidence_on"], on)
    current["last_learning_update"] = max(current["last_learning_update"], on)
    attempt = {"on": on, "course": review["course"], "target": f"{args.review_id}/{args.criterion_id}",
               "condition": args.condition, "support": args.support, "result": args.result, "log": args.evidence}
    if args.session:
        attempt["session"] = args.session
    return attempt, {"review_id": args.review_id, "lifecycle": review["lifecycle"],
                     "remaining": [c["criterion_id"] for c in remaining], "due_on": review["due_on"]}


def write_review_defer(current, reviews, args, on):
    review = review_of(reviews, args.review_id)
    if review["lifecycle"] != "open":
        raise ValueError(f"review-defer: {args.review_id} is not open")
    frozen_guard("review-defer", course_of(current, review["course"]))
    to = iso(args.to)
    if to <= review["due_on"] or to < on:
        raise ValueError(f"review-defer: --to must be later than the current due date {review['due_on']} and not in the past")
    review.setdefault("deferrals", []).append({"recorded_on": on, "previous_due_on": review["due_on"], "due_on": to,
                                               "reason": args.reason, "evidence_path": args.evidence})
    if review["defer_count"] is not None:
        review["defer_count"] += 1
    review["due_on"] = to
    return {"review_id": args.review_id, "due_on": to, "defer_count": review["defer_count"]}


def write_attempt(current, args, on):
    course_of(current, args.course_id)
    record = {"on": on, "course": args.course_id, "target": args.target, "condition": args.condition,
              "support": args.support, "result": args.result, "log": args.evidence}
    if args.session:
        record["session"] = args.session
    if args.flagged is not None or args.self_found is not None:
        record["flagged"], record["self_found"] = args.flagged, args.self_found
    current["last_learning_update"] = max(current["last_learning_update"], on)
    return record


def write_session(root, current, args, now):
    """One session event; only `end` changes state, filing the log first in recent_logs."""
    records, errors = read_jsonl(root, SESSIONS)
    if errors:
        raise ValueError(errors[0])
    at = args.at or now
    if at.tzinfo is None:
        at = at.replace(tzinfo=ZoneInfo(current["timezone"]))
    stamp = at.isoformat(timespec="minutes")
    if args.action == "start":
        course = course_of(current, args.course)
        if args.tier != "delegate" and course["status"] in ("paused", "archived"):
            raise ValueError(f"session start: {args.course} is {course['status']}; change its status first (PROTOCOL §9)")
        day = at.date().isoformat()
        number = 1 + sum(1 for _, e in records
                         if e.get("event") == "start" and str(e.get("session_id", "")).startswith(day + "-"))
        record = {"event": "start", "session_id": f"{day}-{number}", "course": args.course, "tier": args.tier,
                  "at": stamp}
        if args.kind:
            record["kind"] = args.kind
        return record, False
    if args.action == "tier":
        return {"event": "tier", "session_id": args.session_id, "tier": args.tier, "at": stamp}, False
    current["recent_logs"] = ([args.log] + [p for p in current["recent_logs"] if p != args.log])[:15]
    return {"event": "end", "session_id": args.session_id, "at": stamp, "log": args.log}, True


WRITERS = ("course", "course-add", "objective", "item", "progress-sync", "review-add", "review-settle", "review-defer", "attempt", "session")


def run_writer(args, current, reviews, today):
    """Apply one writer command: validate, write state and views, then append any journal record."""
    root = args.root
    on = iso(getattr(args, "on", None)) or today.isoformat()
    overrides, reviews_changed, journal, changes_state, rollback = None, False, None, True, None
    if args.command == "course":
        result = write_course(current, args)
    elif args.command == "course-add":
        overrides, result, rollback = write_course_add(root, current, args, on)
    elif args.command == "objective":
        current["objective"] = args.text
        result = {"objective": args.text}
    elif args.command == "item":
        overrides, result = write_item(root, current, args, on)
    elif args.command == "progress-sync":
        overrides, result = write_progress_sync(root, current, args)
        if overrides is None:
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 1
    elif args.command == "review-add":
        result, reviews_changed = write_review_add(current, reviews, args, on), True
    elif args.command == "review-settle":
        attempt, result = write_review_settle(current, reviews, args, on)
        journal, reviews_changed = (ATTEMPTS, attempt), True
    elif args.command == "review-defer":
        result, reviews_changed = write_review_defer(current, reviews, args, on), True
    elif args.command == "attempt":
        journal = (ATTEMPTS, write_attempt(current, args, on))
        result = {"recorded": journal[1]["target"]}
    else:
        record, changes_state = write_session(root, current, args, datetime.now(ZoneInfo(current["timezone"])))
        journal, result = (SESSIONS, record), {"session_id": record["session_id"], "event": record["event"]}
    if journal is not None:
        ref, record = journal
        if ref == ATTEMPTS:
            errors = attempt_errors(root, current, reviews, record, f"{ATTEMPTS}:new", {})
        else:
            errors = [e for e in session_errors(root, current, read_jsonl(root, SESSIONS)[0] + [("new", record)])
                      if e.startswith(f"{SESSIONS}:new")]
        if errors:
            print(json.dumps({"errors": errors}, ensure_ascii=False, indent=2))
            return 1
    if changes_state:
        try:
            errors, _ = publish(root, current, reviews, today.isoformat(), overrides, reviews_changed)
        except Exception:
            if rollback is not None:
                rollback()
            raise
        if errors:
            if rollback is not None:
                rollback()
            print(json.dumps({"errors": errors}, ensure_ascii=False, indent=2))
            return 1
        if args.command == "course" and getattr(args, "status", None) is not None:
            _update_registry_status(root, args.course_id, args.status)
    if journal is not None:
        append_jsonl(root, *journal)
    print(json.dumps({"ok": True} | result, ensure_ascii=False, indent=2))
    return 0


def attempt_fields(parser):
    parser.add_argument("--condition", required=True, choices=CONDITIONS)
    parser.add_argument("--support", required=True, choices=SUPPORT)
    parser.add_argument("--result", required=True, choices=RESULTS)
    parser.add_argument("--evidence", required=True, help="session log that holds the attempt")
    parser.add_argument("--session")
    parser.add_argument("--on", type=date.fromisoformat)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    commands = parser.add_subparsers(dest="command", required=True)
    initializing = commands.add_parser("init", help="initialize a fresh learning workspace (zero-course by default)")
    initializing.add_argument("--timezone", help="IANA timezone (auto-detected if omitted)")
    initializing.add_argument("--course", action="append", default=[],
                              help="optional example course ID under curriculum/examples/ (repeatable)")
    initializing.add_argument("--demo", action="store_true",
                              help="populate a sandbox demo workspace (refuses if state already exists, even with --force)")
    initializing.add_argument("--force", action="store_true", help="overwrite existing state files (ignored by --demo)")
    initializing.add_argument("--on", type=date.fromisoformat)
    planning = commands.add_parser("plan", help="compute one course's schedule (default: focus) without modifying files")
    planning.add_argument("--on", type=date.fromisoformat)
    planning.add_argument("--carrier", action="append", default=[])
    planning.add_argument("--course")
    resuming = commands.add_parser("resume", help="read-only course navigation; defaults to continuing without new reviews")
    resuming.add_argument("--course")
    resuming.add_argument("--mode", choices=("new", "continuing", "maintenance", "tooling"), default="continuing")
    resuming.add_argument("--on", type=date.fromisoformat)
    resuming.add_argument("--carrier", action="append", default=[])
    detail = commands.add_parser("review", help="load one review and its evidence pointers")
    detail.add_argument("review_id")
    rendering = commands.add_parser("render", help="render the compact snapshot")
    rendering.add_argument("--on", type=date.fromisoformat)
    rendering.add_argument("--write", action="store_true")
    commands.add_parser("check", help="validate references, queue, journals and generated view")
    measuring = commands.add_parser("metrics", help="static recovery bytes and journal counts; no latency inference")
    measuring.add_argument("--since", type=date.fromisoformat)
    measuring.add_argument("--course")
    paneling = commands.add_parser("panel", help="read-only facts for the session-start panel")
    paneling.add_argument("--at", type=parse_iso_datetime)
    paneling.add_argument("--format", choices=("json", "text"), default="json",
                          help="output JSON (default) or numbered plain-text menu for CLI agents")
    paneling.add_argument("--render-html", choices=("start", "close"),
                          help="render system/start-panel.html or system/close-panel.html with live data")
    paneling.add_argument("--extra-json", help="optional JSON object merged into rendered HTML DATA (e.g. tasks/candidates)")
    paneling.add_argument("--out", help="workspace-relative file path to write rendered HTML (default: stdout)")
    course_cmd = commands.add_parser("course", help="rewrite a course's dashboard cells, status or role; --focus makes it the session focus")
    course_cmd.add_argument("course_id")
    for flag in COURSE_CELLS:
        course_cmd.add_argument(f"--{flag}")
    course_cmd.add_argument("--status", choices=COURSE_STATUSES)
    course_cmd.add_argument("--role", choices=COURSE_ROLES)
    course_cmd.add_argument("--focus", action="store_true")
    course_add_cmd = commands.add_parser("course-add", help="register a new course (scaffold from template or copy from curriculum/examples/)")
    course_add_cmd.add_argument("course_id")
    course_add_cmd.add_argument("--role", required=True, choices=COURSE_ROLES)
    course_add_cmd.add_argument("--status", choices=("onboarding", "planned", "ready", "active"))
    course_add_cmd.add_argument("--title")
    course_add_cmd.add_argument("--unit")
    course_add_cmd.add_argument("--summary")
    course_add_cmd.add_argument("--next")
    course_add_cmd.add_argument("--scaffold", action="store_true", help="create starter COURSE.md and sources.json")
    course_add_cmd.add_argument("--from-example", help="copy bundled example from curriculum/examples/<id>/")
    course_add_cmd.add_argument("--with-baseline", action="store_true", help="enable capability-track baseline and anti-starvation fields")
    course_add_cmd.add_argument("--focus", action="store_true")
    course_add_cmd.add_argument("--on", type=date.fromisoformat)
    objective_cmd = commands.add_parser("objective", help="rewrite the global objective note")
    objective_cmd.add_argument("text")
    item_cmd = commands.add_parser("item", help="rewrite one progress item; the level is kept unless --level is given")
    item_cmd.add_argument("course_id")
    item_cmd.add_argument("item_id")
    item_cmd.add_argument("--state", required=True, choices=tuple(PROGRESS_STATES))
    item_cmd.add_argument("--level", choices=LEVELS + ("none",))
    item_cmd.add_argument("--note", required=True)
    item_cmd.add_argument("--evidence", action="append", default=[])
    item_cmd.add_argument("--on", type=date.fromisoformat)
    sync_cmd = commands.add_parser("progress-sync", help="add new coverage items as untaught without deleting orphaned entries")
    sync_cmd.add_argument("course_id")
    sync_cmd.add_argument("--on", type=date.fromisoformat)
    adding = commands.add_parser("review-add", help="open a review; --merge adds criteria to an open one instead")
    adding.add_argument("review_id")
    adding.add_argument("--course", required=True)
    adding.add_argument("--merge", action="store_true")
    adding.add_argument("--target")
    adding.add_argument("--kind", choices=tuple(KIND))
    adding.add_argument("--priority", choices=tuple(PRIORITY))
    adding.add_argument("--due", type=date.fromisoformat)
    adding.add_argument("--criterion", action="append", default=[], help="ID=TARGET; repeatable")
    adding.add_argument("--evidence", required=True)
    adding.add_argument("--context", required=True)
    adding.add_argument("--mode", choices=("question", "observation"), default="question")
    adding.add_argument("--carrier")
    adding.add_argument("--on", type=date.fromisoformat)
    settling = commands.add_parser("review-settle", help="settle one criterion after an attempt; starts the next cycle")
    settling.add_argument("review_id")
    settling.add_argument("criterion_id")
    attempt_fields(settling)
    settling.add_argument("--close", action="store_true")
    settling.add_argument("--next-due", type=date.fromisoformat)
    settling.add_argument("--kind", choices=tuple(KIND))
    settling.add_argument("--priority", choices=tuple(PRIORITY))
    settling.add_argument("--context")
    deferring = commands.add_parser("review-defer", help="move a due date later with a recorded reason")
    deferring.add_argument("review_id")
    deferring.add_argument("--to", required=True, type=date.fromisoformat)
    deferring.add_argument("--reason", required=True)
    deferring.add_argument("--evidence", required=True)
    deferring.add_argument("--on", type=date.fromisoformat)
    attempting = commands.add_parser("attempt", help="journal one learner attempt: condition, support, result")
    attempting.add_argument("course_id")
    attempting.add_argument("target", help="progress item ID, or review_id/criterion_id")
    attempt_fields(attempting)
    attempting.add_argument("--flagged", type=int)
    attempting.add_argument("--self-found", type=int)
    session_cmd = commands.add_parser("session", help="journal a session start, tier change or end")
    actions = session_cmd.add_subparsers(dest="action", required=True)
    starting = actions.add_parser("start")
    starting.add_argument("--course", required=True)
    starting.add_argument("--tier", required=True, choices=TIERS)
    starting.add_argument("--kind", choices=SESSION_KINDS)
    starting.add_argument("--at", type=parse_iso_datetime)
    tiering = actions.add_parser("tier")
    tiering.add_argument("session_id")
    tiering.add_argument("tier", choices=TIERS)
    tiering.add_argument("--at", type=parse_iso_datetime)
    ending = actions.add_parser("end")
    ending.add_argument("session_id")
    ending.add_argument("--log", required=True)
    ending.add_argument("--at", type=parse_iso_datetime)
    args = parser.parse_args(argv)
    if args.command == "init":
        if args.demo:
            if args.course:
                raise ValueError("--demo cannot be combined with --course")
            result = init_demo_workspace(args.root, timezone=args.timezone, on=args.on)
        else:
            result = init_workspace(args.root, timezone=args.timezone, courses=args.course, force=args.force, on=args.on)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.command == "resume" and args.mode == "tooling":
        print(json.dumps(tooling_resume(args.root, args.course), ensure_ascii=False, indent=2))
        return 0
    current, reviews = load(args.root)
    errors = validate_data(current, reviews)
    if errors:
        print(json.dumps({"errors": errors}, ensure_ascii=False, indent=2))
        return 1
    today = datetime.now(ZoneInfo(current["timezone"])).date()
    if args.command in WRITERS:
        return run_writer(args, current, reviews, today)
    if args.command == "plan":
        course = args.course or current["focus_course"]
        if course is not None and course not in {c["course_id"] for c in current["courses"]}:
            parser.error(f"unknown course: {course}")
        result = plan(current | {"focus_course": course}, reviews, (args.on or today).isoformat(), args.carrier)
    elif args.command == "resume":
        # No check()/render() here: those compute a snapshot review plan.
        result = resume(current, reviews, args.course, args.mode, (args.on or today).isoformat(), args.carrier, root=args.root)
    elif args.command == "review":
        result = next((r for r in reviews["items"] if r["review_id"] == args.review_id), None)
        if result is None:
            parser.error("unknown review_id")
    elif args.command == "render":
        on = (args.on or today).isoformat()
        if args.write:
            errors, size = publish(args.root, current, reviews, on)
            if errors:
                print(json.dumps({"errors": errors}, ensure_ascii=False, indent=2))
                return 1
            result = {"written": "MEMORY.md", "bytes": size, "as_of": on}
        else:
            errors = publication_preflight(args.root, current, reviews)
            if errors:
                print(json.dumps({"errors": errors}, ensure_ascii=False, indent=2))
                return 1
            current["view_date"] = on
            print(render(current, reviews), end="")
            return 0
    elif args.command == "panel":
        at = args.at or datetime.now(ZoneInfo(current["timezone"]))
        if at.tzinfo is None:
            at = at.replace(tzinfo=ZoneInfo(current["timezone"]))
        result = panel(args.root, current, reviews, at)
        if args.render_html:
            extra = None
            if args.extra_json is not None:
                try:
                    extra = json.loads(args.extra_json)
                except ValueError as exc:
                    raise ValueError(f"invalid --extra-json: {exc}") from exc
            html = render_panel_html(args.root, args.render_html, result, extra=extra)
            if args.out:
                dest = _safe_output_path(args.root, args.out)
                write_text(dest, html)
                print(json.dumps({"ok": True, "rendered": args.render_html, "out": args.out,
                                  "bytes": len(html.encode("utf-8"))}, ensure_ascii=False, indent=2))
            else:
                print(html, end="")
            return 0
        if args.out or args.extra_json is not None:
            raise ValueError("--out and --extra-json require --render-html start|close")
        if args.format == "text":
            print(format_panel_text(result), end="")
            return 0
    elif args.command == "check":
        errors = check(args.root, current, reviews)
        result = {"ok": not errors, "errors": errors,
                  "warnings": [] if errors else advisories(args.root, current, today.isoformat()),
                  "unknown_imported_first_due": sum(r["first_due_on"] is None for r in reviews["items"]),
                  "boundary": "Checks structure and references, not learner mastery or skill behavior."}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return int(bool(errors))
    else:
        focus = next((c for c in current["courses"] if c["course_id"] == current["focus_course"]), None)
        extra = [focus[k] for k in ("contract", "coverage_index", "coverage_current") if k in focus] if focus else []
        paths = ["AGENTS.md", "system/PROTOCOL.md", "MEMORY.md", "curriculum/registry.md"] + extra
        result = {"startup_document_bytes": {p: (args.root / p).stat().st_size for p in paths},
                  "total_bytes": sum((args.root / p).stat().st_size for p in paths),
                  "journal": journal_metrics(args.root, iso(args.since), args.course),
                  "boundary": "Text sizes and journal counts only; excludes conditional skills, selected evidence, "
                              "tool output and actual latency. Journal counts cover only what writers recorded."}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(f"state error: {exc}", file=sys.stderr)
        sys.exit(1)
