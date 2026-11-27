#!/usr/bin/env python3
"""Platform-agnostic + manual assignment deadlines -> materials/deadlines.json & materials/DEADLINES.md.

Manual entries and local offline-submission marks live in the git-tracked
instance file `config/deadlines.manual.json` so they survive machine moves and
`materials/` cleanups. Raw platform fetches are cached in
`materials/_sync/deadlines.platform.json`. `render --write` merges both sources
into the generated views `materials/deadlines.json` and `materials/DEADLINES.md`.

Never stores scores, grades, comments, or assignment descriptions.
"""

import argparse
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[0]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import materials as M  # noqa: E402
import platform_sync as PS  # noqa: E402


MANUAL_SOURCE = "config/deadlines.manual.json"
PLATFORM_CACHE = "materials/_sync/deadlines.platform.json"
SNAPSHOT = "materials/deadlines.json"
VIEW = "materials/DEADLINES.md"
SUBCOMMANDS = ("sync", "add", "done", "mark-offline", "render")


def local_iso(value, root=ROOT):
    return PS.parse_time(value, root=root).isoformat(timespec="minutes") if value else None


def load_manual(root=ROOT):
    path = Path(root) / MANUAL_SOURCE
    if not path.is_file():
        return {"schema_version": 1, "updated_at": None, "items": [], "offline_submitted": []}
    data = M.read_json(path)
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError(f"{path}: expected object with schema_version == 1")
    items = data.get("items")
    offline = data.get("offline_submitted")
    if not isinstance(items, list):
        raise ValueError(f"{path}: items must be an array")
    if offline is None:
        offline = []
    if not isinstance(offline, list):
        raise ValueError(f"{path}: offline_submitted must be an array")
    return {
        "schema_version": 1,
        "updated_at": data.get("updated_at"),
        "items": items,
        "offline_submitted": offline,
    }


def save_manual(root, data):
    data = dict(data)
    data["schema_version"] = 1
    data["updated_at"] = M.now_iso(root)
    M.write_json(Path(root) / MANUAL_SOURCE, data)


def load_platform_cache(root=ROOT):
    path = Path(root) / PLATFORM_CACHE
    if not path.is_file():
        return None
    data = M.read_json(path)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected object")
    return data


def add_manual(root, course_id, name, due_at=None, lock_at=None, note="", item_id=None):
    data = load_manual(root)
    due_iso = local_iso(due_at, root=root) if due_at else None
    lock_iso = local_iso(lock_at, root=root) if lock_at else None
    existing_ids = {str(i.get("id")) for i in data["items"]}
    if item_id is None:
        n = 1
        while f"m{n}" in existing_ids:
            n += 1
        item_id = f"m{n}"
    elif item_id in existing_ids:
        raise ValueError(f"manual deadline id already exists: {item_id}")
    entry = {
        "id": item_id,
        "course": course_id,
        "name": name.strip(),
        "due_at": due_iso,
        "lock_at": lock_iso,
        "status": "open",
        "completed_at": None,
    }
    if note:
        entry["note"] = note.strip()
    data["items"].append(entry)
    save_manual(root, data)
    return entry


def done_manual(root, course_id, target):
    data = load_manual(root)
    matched = None
    for item in data["items"]:
        if item.get("course") != course_id:
            continue
        if item.get("id") == target or item.get("name") == target:
            matched = item
            break
    if matched is None:
        raise ValueError(f"manual deadline not found in {course_id}: {target}")
    matched["status"] = "done"
    matched["completed_at"] = M.now_iso(root)
    save_manual(root, data)
    return matched


def mark_offline_submitted(root, course_id, remote_id, note="", undo=False):
    data = load_manual(root)
    rid = str(remote_id)
    records = [
        r for r in data["offline_submitted"]
        if not (r.get("course") == course_id and str(r.get("remote_id")) == rid)
    ]
    if undo:
        removed = len(records) != len(data["offline_submitted"])
        data["offline_submitted"] = records
        save_manual(root, data)
        return {"course": course_id, "remote_id": rid, "offline_submitted": False, "removed": removed}
    record = {
        "course": course_id,
        "remote_id": rid,
        "submitted_at": M.now_iso(root),
    }
    if note:
        record["note"] = note.strip()
    records.append(record)
    data["offline_submitted"] = records
    save_manual(root, data)
    return record


def collect_platform(root, config_path=None, client=None, on=None):
    """Fetch active-term platform assignments; strip scores, grades, comments, and descriptions."""
    root = Path(root)
    cfg_path, cfg = PS.load_platform_config(root, config_path)
    adapter_name = cfg["adapter"]
    client = client or PS.AdapterClient(cfg["command"], cfg_path, cwd=root)
    on = on or M.today(root)
    snapshot = {
        "schema_version": 1,
        "source": adapter_name,
        "checked_at": M.now_iso(root),
        "courses": {},
    }
    for course_id, manifest in M.load_all(root).items():
        platform = manifest.get("platform")
        if not isinstance(platform, dict) or platform.get("adapter") != adapter_name:
            continue
        if not M.term_active(platform, on=on, root=root):
            continue
        try:
            listed = client.assignments(platform["course_id"])
            if not isinstance(listed, list):
                raise PS.AdapterError("unexpected assignments response shape")
        except (PS.AdapterError, subprocess.TimeoutExpired, OSError) as exc:
            snapshot["courses"][course_id] = {"status": "error", "error": str(exc)[:160]}
            continue
        assignments = []
        for a in listed:
            if not isinstance(a, dict) or a.get("published") is False:
                continue
            rid = str(a["remote_id"])
            state_val = a.get("submission_state") or "unknown"
            if state_val not in ("unsubmitted", "submitted", "graded", "unknown"):
                state_val = "unknown"
            entry = {
                "remote_id": rid,
                "name": str(a.get("name") or rid),
                "due_at": local_iso(a.get("due_at"), root=root),
                "lock_at": local_iso(a.get("lock_at"), root=root),
                "submission_state": state_val,
                "submitted_at": local_iso(a.get("submitted_at"), root=root),
                "offline": bool(a.get("offline")),
            }
            safe_url = PS._safe_page_url(a.get("url"))
            if safe_url:
                entry["url"] = safe_url
            assignments.append(entry)
        snapshot["courses"][course_id] = {
            "status": "ok",
            "term_start": local_iso(platform["term_start"], root=root),
            "assignments": assignments,
        }
    return snapshot


def classify(platform_snapshot, manual_data, now=None, root=ROOT):
    """Merge platform cache + manual source into 7 structured groups (respecting offline_submitted marks)."""
    now = now or datetime.now(M.get_tz(root))
    groups = {
        "upcoming": [],
        "overdue": [],
        "undated": {},
        "offline": {},
        "unknown": {},
        "earlier": {},
        "errors": {},
        "marked_offline": 0,
    }
    offline_marks = {
        (r.get("course"), str(r.get("remote_id")))
        for r in (manual_data or {}).get("offline_submitted", [])
        if r.get("course") and r.get("remote_id") is not None
    }
    if platform_snapshot:
        for course_id, entry in (platform_snapshot.get("courses") or {}).items():
            if entry.get("status") != "ok":
                groups["errors"][course_id] = entry.get("error") or "query failed"
                continue
            term_start = PS.parse_time(entry["term_start"], root=root) if entry.get("term_start") else None
            for a in entry.get("assignments") or []:
                rid = str(a.get("remote_id", ""))
                if (course_id, rid) in offline_marks:
                    groups["marked_offline"] += 1
                    continue
                st = a.get("submission_state") or "unknown"
                if st == "unknown":
                    groups["unknown"].setdefault(course_id, []).append(a["name"])
                elif st != "unsubmitted":
                    continue
                elif a.get("offline"):
                    groups["offline"].setdefault(course_id, []).append(a["name"])
                elif a.get("due_at") is None:
                    groups["undated"].setdefault(course_id, []).append(a["name"])
                else:
                    due = PS.parse_time(a["due_at"], root=root)
                    if term_start is not None and due < term_start:
                        groups["earlier"].setdefault(course_id, []).append(a["name"])
                    else:
                        groups["upcoming" if due >= now else "overdue"].append((due, course_id, a))

    for item in (manual_data or {}).get("items", []):
        if item.get("status") != "open":
            continue
        course_id = item["course"]
        if item.get("due_at") is None:
            groups["undated"].setdefault(course_id, []).append(item["name"])
        else:
            due = PS.parse_time(item["due_at"], root=root)
            groups["upcoming" if due >= now else "overdue"].append((due, course_id, item))

    groups["upcoming"].sort(key=lambda row: (row[0], row[1], row[2].get("name", "")))
    groups["overdue"].sort(key=lambda row: (row[0], row[1], row[2].get("name", "")), reverse=True)
    return groups


def render_markdown(merged_snapshot, groups, now=None, root=ROOT):
    now = now or datetime.now(M.get_tz(root))

    def when(due):
        days = (due.date() - now.date()).days
        rel = "今天" if days == 0 else "明天" if days == 1 else f"{days} 天后" if days > 0 else f"过期 {-days} 天"
        return f"{due:%m-%d %H:%M}（{rel}）"

    def table(rows, closed=False):
        if not rows:
            return ["无。"]
        lines = ["| 截止 | 课程 | 作业 |", "|---|---|---|"]
        for due, course_id, a in rows:
            lock = PS.parse_time(a["lock_at"], root=root) if a.get("lock_at") else None
            note = "，已关闭提交" if closed and lock is not None and lock < now else ""
            lines.append(f"| {when(due)}{note} | `{course_id}` | {str(a['name']).replace('|', '/')} |")
        return lines

    def by_course(names):
        return [f"- `{course_id}`：{len(items)} 项（{'、'.join(items)}）" for course_id, items in sorted(names.items())] or ["无。"]

    checked = (merged_snapshot.get("checked_at") or "")[:16].replace("T", " ")
    source = merged_snapshot.get("source") or "manual"
    lines = [
        "# 作业截止",
        "",
        f"由 `python3 scripts/deadlines.py` 生成（来源：`{source}`，更新时间 `{checked}`），请勿手改。"
        "平台快照只反映线上提交状态，看不到纸质上交（可用 `deadlines.py mark-offline` 标记）；"
        "告诉学习者某项未交之前先现查。",
    ]
    if groups["marked_offline"]:
        lines.append(f"已通过 `{MANUAL_SOURCE}` 标记线下提交：{groups['marked_offline']} 项（已从欠交清单移除）。")
    lines += ["", "## 未交，尚未截止", ""] + table(groups["upcoming"])
    lines += ["", "## 未交，已过截止", ""] + table(groups["overdue"], closed=True)
    lines += ["", "## 未交，无截止日期", ""] + by_course(groups["undated"])
    lines += ["", "## 线下提交（平台不显示状态）", ""] + by_course(groups["offline"])
    if groups["earlier"]:
        lines += ["", "## 截止早于本学期（往年遗留，不算欠交）", ""] + by_course(groups["earlier"])
    if groups["unknown"]:
        lines += ["", "## 提交状态未知", ""] + by_course(groups["unknown"])
    if groups["errors"]:
        lines += ["", "## 查询失败（不代表没有作业）", ""]
        lines += [f"- `{course_id}`：{error}" for course_id, error in sorted(groups["errors"].items())]
    return "\n".join(lines) + "\n"


def build_merged_snapshot(platform_snapshot, manual_data, now=None, root=ROOT):
    groups = classify(platform_snapshot, manual_data, now=now, root=root)
    has_platform = platform_snapshot is not None
    has_manual = bool((manual_data or {}).get("items") or (manual_data or {}).get("offline_submitted"))
    if has_platform and has_manual:
        source = f"{platform_snapshot.get('source', 'platform')}+manual"
    elif has_platform:
        source = platform_snapshot.get("source", "platform")
    else:
        source = "manual"
    checked_at = (
        (platform_snapshot or {}).get("checked_at")
        or (manual_data or {}).get("updated_at")
        or M.now_iso(root)
    )
    owed = [
        {"course": course_id, "name": a["name"], "due_at": a["due_at"], "lock_at": a.get("lock_at")}
        for _, course_id, a in sorted(groups["upcoming"] + groups["overdue"], key=lambda row: (row[0], row[1]))
    ]
    courses_summary = {}
    if platform_snapshot:
        for cid, entry in (platform_snapshot.get("courses") or {}).items():
            courses_summary[cid] = {"status": entry.get("status", "ok")}
            if entry.get("error"):
                courses_summary[cid]["error"] = entry["error"]
    for item in (manual_data or {}).get("items", []):
        courses_summary.setdefault(item["course"], {"status": "ok"})
    merged = {
        "schema_version": 1,
        "source": source,
        "checked_at": checked_at,
        "owed": owed,
        "courses": courses_summary,
    }
    return merged, groups


def render_views(root=ROOT, write=False, now=None):
    root = Path(root)
    platform_snapshot = load_platform_cache(root)
    manual_data = load_manual(root)
    merged, groups = build_merged_snapshot(platform_snapshot, manual_data, now=now, root=root)
    markdown = render_markdown(merged, groups, now=now, root=root)
    if write:
        M.write_json(root / SNAPSHOT, merged)
        view_path = root / VIEW
        view_path.parent.mkdir(parents=True, exist_ok=True)
        view_path.write_text(markdown, encoding="utf-8")
    return {
        "ok": not groups["errors"],
        "written": bool(write),
        "source": merged["source"],
        "checked_at": merged["checked_at"],
        "upcoming": len(groups["upcoming"]),
        "overdue": len(groups["overdue"]),
        "undated": sum(len(v) for v in groups["undated"].values()),
        "marked_offline": groups["marked_offline"],
        "errors": groups["errors"],
    }


def refresh(root=ROOT, config_path=None, client=None, write=False, on=None, now=None):
    root = Path(root)
    platform_snapshot = collect_platform(root, config_path=config_path, client=client, on=on)
    manual_data = load_manual(root)
    merged, groups = build_merged_snapshot(platform_snapshot, manual_data, now=now, root=root)
    courses = platform_snapshot.get("courses") or {}
    answered = any(entry.get("status") == "ok" for entry in courses.values())
    # If every queried course failed, keep the previous snapshot and older timestamp intact.
    should_write = bool(write and (answered or not courses))
    if should_write:
        M.write_json(root / PLATFORM_CACHE, platform_snapshot)
        M.write_json(root / SNAPSHOT, merged)
        view_path = root / VIEW
        view_path.parent.mkdir(parents=True, exist_ok=True)
        view_path.write_text(render_markdown(merged, groups, now=now, root=root), encoding="utf-8")
    return {
        "ok": not groups["errors"],
        "written": should_write,
        "source": merged["source"],
        "checked_at": merged["checked_at"],
        "courses": len(courses),
        "upcoming": len(groups["upcoming"]),
        "overdue": len(groups["overdue"]),
        "undated": sum(len(v) for v in groups["undated"].values()),
        "marked_offline": groups["marked_offline"],
        "errors": groups["errors"],
    }


def _normalize_argv(argv):
    args = list(sys.argv[1:] if argv is None else argv)
    # Allow `deadlines.py --write` shorthand to invoke `sync --write` seamlessly.
    if any(tok in ("-h", "--help") for tok in args):
        return args
    if not any(tok in SUBCOMMANDS for tok in args):
        # Insert `sync` after any leading --root <val> pair.
        idx = 0
        while idx < len(args) and args[idx] == "--root" and idx + 1 < len(args):
            idx += 2
        args.insert(idx, "sync")
    return args


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=ROOT)
    sub = parser.add_subparsers(dest="command", required=True)

    p_sync = sub.add_parser("sync", help="fetch platform assignments, merge manual entries, and optionally write views")
    p_sync.add_argument("--config", help="path to platform config JSON (default: <root>/config/platform.json)")
    p_sync.add_argument("--write", action="store_true", help=f"write {SNAPSHOT} and {VIEW}")
    p_sync.add_argument("--on", help="override date YYYY-MM-DD for active-term filtering")

    p_add = sub.add_parser("add", help=f"add a manual deadline entry into {MANUAL_SOURCE}")
    p_add.add_argument("course_id")
    p_add.add_argument("--name", required=True)
    p_add.add_argument("--due", help="ISO-8601 datetime with timezone (omit for undated)")
    p_add.add_argument("--lock-at", help="optional ISO-8601 lock datetime")
    p_add.add_argument("--note", default="")
    p_add.add_argument("--id", dest="item_id")

    p_done = sub.add_parser("done", help=f"mark a manual deadline as completed in {MANUAL_SOURCE}")
    p_done.add_argument("course_id")
    p_done.add_argument("target", help="manual item id or exact assignment name")

    p_off = sub.add_parser("mark-offline", help="mark a platform assignment (by remote_id) as submitted offline")
    p_off.add_argument("course_id")
    p_off.add_argument("remote_id")
    p_off.add_argument("--note", default="")
    p_off.add_argument("--undo", action="store_true", help="remove an existing offline-submitted mark")

    p_render = sub.add_parser("render", help=f"merge cached platform snapshot + {MANUAL_SOURCE} into views")
    p_render.add_argument("--write", action="store_true", help=f"write {SNAPSHOT} and {VIEW}")
    p_render.add_argument("--now", help="override current ISO-8601 datetime for grouping")

    args = parser.parse_args(_normalize_argv(argv))
    try:
        if args.command == "sync":
            on = datetime.fromisoformat(args.on).date() if args.on else None
            result = refresh(args.root, config_path=args.config, write=args.write, on=on)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result["ok"] else 1
        if args.command == "add":
            entry = add_manual(args.root, args.course_id, args.name, due_at=args.due, lock_at=args.lock_at,
                               note=args.note, item_id=args.item_id)
            print(json.dumps({"ok": True, "item": entry, "source_file": MANUAL_SOURCE}, ensure_ascii=False, indent=2))
            return 0
        if args.command == "done":
            entry = done_manual(args.root, args.course_id, args.target)
            print(json.dumps({"ok": True, "item": entry, "source_file": MANUAL_SOURCE}, ensure_ascii=False, indent=2))
            return 0
        if args.command == "mark-offline":
            rec = mark_offline_submitted(args.root, args.course_id, args.remote_id, note=args.note, undo=args.undo)
            print(json.dumps({"ok": True, "record": rec, "source_file": MANUAL_SOURCE}, ensure_ascii=False, indent=2))
            return 0
        now = PS.parse_time(args.now, root=args.root) if args.now else None
        result = render_views(args.root, write=args.write, now=now)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["ok"] else 1
    except (ValueError, PS.AdapterError, OSError) as exc:
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:200]}"}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
