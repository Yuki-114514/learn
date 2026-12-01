#!/usr/bin/env python3
"""Per-course source manifests: validation, status view and pending work.

`curriculum/<course-id>/sources.json` is the single writable record of which
materials exist, which are current, and how far each has moved through
download -> PDF conversion. Originals live under the git-ignored
`materials/<course-id>/`.
"""

import argparse
from contextlib import contextmanager
from datetime import date, datetime, timedelta
import fcntl
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = 1
CATEGORIES = ("讲义", "教材", "参考资料", "作业", "其他")
STATUSES = ("active", "superseded", "locked", "missing_remote", "reference", "wanted")
ORIGINS = ("platform_file", "platform_link", "local", "repo", "url")
OFFICE = {".ppt", ".pptx", ".doc", ".docx"}
# After this many failed exports the automated run stops retrying and the item waits for a person.
CONVERT_ATTEMPTS = 3
STALE_DAYS = 3
EXTERNAL_REF = re.compile(r"(?:~|/(?:Users|home)/[^/\s`]+)/(?:Downloads|Desktop|Documents)/[^`\n，；。（]*")
NOT_A_SOURCE = "（非资料）"


def get_tz(root=ROOT):
    """Use state/current.json's IANA timezone when available, else the system local timezone in memory."""
    state_path = Path(root) / "state" / "current.json"
    if state_path.is_file():
        try:
            data = json.loads(state_path.read_text(encoding="utf-8"))
            zone = data.get("timezone") if isinstance(data, dict) else None
            if isinstance(zone, str) and zone.strip():
                return ZoneInfo(zone)
        except (ValueError, OSError, ZoneInfoNotFoundError):
            pass
    return datetime.now().astimezone().tzinfo


def today(root=ROOT):
    return datetime.now(get_tz(root)).date()


def now_iso(root=ROOT):
    return datetime.now(get_tz(root)).isoformat(timespec="seconds")


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=f".{path.name}.", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def manifest_path(root, course_id):
    return Path(root) / "curriculum" / course_id / "sources.json"


def load_all(root):
    manifests = {}
    for path in sorted((Path(root) / "curriculum").glob("*/sources.json")):
        if path.parent.name in ("templates", "examples"):
            continue
        manifests[path.parent.name] = read_json(path)
    return manifests


def new_manifest(course_id, root=ROOT):
    return {"schema": SCHEMA, "course_id": course_id, "updated_at": now_iso(root),
            "platform": None, "channels": {}, "items": []}


def resolve(root, relative):
    """Resolve a repo-relative path and refuse anything that escapes the workspace."""
    if not isinstance(relative, str) or not relative or relative.startswith("/"):
        raise ValueError(f"path must be repo-relative: {relative!r}")
    path = (Path(root) / relative).resolve()
    if not path.is_relative_to(Path(root).resolve()):
        raise ValueError(f"path escapes workspace: {relative}")
    return path


def readable_pdf(item):
    """The PDF to read or hand to the learner: the original if it is a PDF, else a verified derivative."""
    if (item.get("path") or "").lower().endswith(".pdf"):
        return item["path"]
    derived = item.get("derived") or {}
    return derived.get("path")


def stage(item):
    """Next pipeline step for one item, or None when nothing is owed."""
    if item["status"] != "active":
        return None
    if item["origin"]["kind"] == "platform_file" and not item.get("path") and not item.get("download_skipped"):
        return "download"
    suffix = Path(item.get("path") or "").suffix.lower()
    if suffix in OFFICE and item["category"] != "其他" and not item.get("no_convert") \
            and not (item.get("derived") or {}).get("path"):
        derived = item.get("derived") or {}
        if not derived.get("error"):
            return "convert"
        # An error recorded before the counter existed counts as one attempt.
        return "convert_abandoned" if derived.get("attempts", 1) >= CONVERT_ATTEMPTS else "convert_failed"
    return None


def _non_empty_str(value):
    return isinstance(value, str) and bool(value.strip())


def validate(root, course_id, manifest, deep=False):
    """Return (errors, warnings). Errors mean the manifest cannot be trusted."""
    errors, warnings = [], []

    def err(msg):
        errors.append(f"{course_id}: {msg}")

    def warn(msg):
        warnings.append(f"{course_id}: {msg}")

    if not isinstance(manifest, dict):
        err("manifest must be an object")
        return errors, warnings
    if manifest.get("schema") != SCHEMA:
        err(f"schema must be {SCHEMA}")
    if manifest.get("course_id") != course_id:
        err("course_id does not match directory")
    items = manifest.get("items")
    if not isinstance(items, list):
        err("items must be an array")
        return errors, warnings
    platform = manifest.get("platform")
    if platform is not None:
        if not isinstance(platform, dict):
            err("platform must be an object or null")
            platform = None
        else:
            for key in ("adapter", "course_id", "term_id", "term_start", "term_end"):
                if not _non_empty_str(platform.get(key)):
                    err(f"platform.{key} missing or not a non-empty string")
    seen = set()
    for index, item in enumerate(items):
        where = f"items[{index}]"
        if not isinstance(item, dict):
            err(f"{where}: expected object")
            continue
        item_id = item.get("id")
        if not isinstance(item_id, str) or not re.fullmatch(r"[a-z0-9-]+:[^\s]+", item_id):
            err(f"{where}: id must look like kind:value")
        elif item_id in seen:
            err(f"{where}: duplicate id {item_id}")
        seen.add(item_id)
        where = item_id if isinstance(item_id, str) else where
        if not _non_empty_str(item.get("title")):
            err(f"{where}: title missing")
        if item.get("category") not in CATEGORIES:
            err(f"{where}: category must be one of {CATEGORIES}")
        if item.get("status") not in STATUSES:
            err(f"{where}: status must be one of {STATUSES}")
        origin = item.get("origin")
        if not isinstance(origin, dict) or origin.get("kind") not in ORIGINS:
            err(f"{where}: origin.kind must be one of {ORIGINS}")
            continue
        if origin["kind"] == "platform_file":
            if not _non_empty_str(origin.get("adapter")) or not _non_empty_str(origin.get("remote_id")):
                err(f"{where}: platform_file needs string adapter and remote_id")
        elif origin["kind"] == "platform_link":
            if not _non_empty_str(origin.get("url")):
                err(f"{where}: platform_link needs string url")
        for key in ("path",):
            if key in item:
                try:
                    path = resolve(root, item[key])
                except ValueError as exc:
                    err(f"{where}: {exc}")
                    continue
                if not path.exists():
                    (err if item["status"] == "active" else warn)(f"{where}: file missing {item[key]}")
                elif deep and item.get("sha256") and sha256(path) != item["sha256"]:
                    err(f"{where}: sha256 mismatch {item[key]}")
        derived = item.get("derived")
        if derived and derived.get("path"):
            try:
                path = resolve(root, derived["path"])
                if not path.exists():
                    err(f"{where}: derived file missing {derived['path']}")
                elif deep and derived.get("sha256") and sha256(path) != derived["sha256"]:
                    err(f"{where}: derived sha256 mismatch")
            except ValueError as exc:
                err(f"{where}: {exc}")
        if stage(item) in ("convert_failed", "convert_abandoned"):
            warn(f"{where}: conversion failed ({item['derived']['error']})")
        if item.get("status") == "wanted":
            if item.get("path"):
                err(f"{where}: wanted item must not have a path")
            warn(f"{where}: needed but not in the workspace ({item.get('title')})")
    for ref in external_refs(root, course_id, manifest):
        warn(f"{ref['log']} cites {ref['path']} which is not registered; run `materials.py add` or `want`")
    ignored = set((manifest.get("policy") or {}).get("ignore_channels", []))
    recorded_channels = manifest.get("channels") or {}
    for name, channel in recorded_channels.items():
        if name in ignored:
            continue
        if isinstance(channel, dict) and channel.get("status") == "error":
            warn(f"channel {name}: {channel.get('status')} {channel.get('error', '')}".rstrip())
    if platform is not None and term_active(platform, root=root):
        checked = manifest.get("checked_at")
        if not checked:
            warn("no successful platform check recorded")
        else:
            try:
                if date.fromisoformat(checked[:10]) < today(root) - timedelta(days=STALE_DAYS):
                    warn(f"platform last checked {checked[:10]} (> {STALE_DAYS} days)")
            except ValueError:
                err(f"invalid checked_at date: {checked!r}")
        for name in platform.get("channels") or ():
            if name in ignored:
                continue
            if name not in recorded_channels:
                warn(f"channel {name} never checked")
    return errors, warnings


def term_active(platform, on=None, root=ROOT):
    on = on or today(root)
    zone = get_tz(root)
    try:
        start = datetime.fromisoformat(platform["term_start"].replace("Z", "+00:00")).astimezone(zone).date()
        end = datetime.fromisoformat(platform["term_end"].replace("Z", "+00:00")).astimezone(zone).date()
    except (KeyError, TypeError, ValueError, AttributeError):
        return False
    return start <= on <= end


def check(root, deep=False, course=None):
    errors, warnings = [], []
    manifests = load_all(root)
    for course_id, manifest in manifests.items():
        if course and course_id != course:
            continue
        e, w = validate(root, course_id, manifest, deep)
        errors += e
        warnings += w
    if not course:
        for contract in sorted((Path(root) / "curriculum").glob("*/COURSE.md")):
            if contract.parent.name not in ("templates", "examples") and contract.parent.name not in manifests:
                warnings.append(f"{contract.parent.name}: no sources.json")
        platform_keys = {}
        for course_id, manifest in manifests.items():
            platform = manifest.get("platform")
            if not isinstance(platform, dict):
                continue
            adapter, remote_id = platform.get("adapter"), platform.get("course_id")
            if not _non_empty_str(adapter) or not _non_empty_str(remote_id):
                continue
            key = (adapter, remote_id)
            if key in platform_keys:
                errors.append(f"{course_id}: platform course {adapter}:{remote_id} also mapped by {platform_keys[key]}")
            platform_keys[key] = course_id
    return errors, warnings


def summarize(manifest):
    counts = {"active": 0, "download": 0, "convert": 0, "convert_failed": 0, "superseded": 0, "locked": 0,
              "wanted": 0}
    for item in manifest["items"]:
        s = stage(item)
        if item["status"] == "active":
            counts["active"] += 1
        if item["status"] in ("superseded", "locked", "wanted"):
            counts[item["status"]] += 1
        if s == "convert_abandoned":
            counts["convert_failed"] += 1
        elif s in counts:
            counts[s] += 1
    return counts


def pending(root, step=None, course=None):
    result = []
    for course_id, manifest in load_all(root).items():
        if course and course_id != course:
            continue
        for item in manifest["items"]:
            s = stage(item)
            if s and (step is None or s == step):
                result.append({"course": course_id, "id": item["id"], "stage": s, "title": item["title"],
                               "category": item["category"], "path": item.get("path"),
                               "pdf": readable_pdf(item)})
    return result


def render_status(root):
    manifests = load_all(root)
    errors, warnings = check(root)
    lines = ["# 课程资料状态", "",
             f"由 `python3 scripts/materials.py status --write` 生成于 {now_iso(root)}，不要手改。"
             "事实来源是各课程的 `curriculum/<id>/sources.json`。", "",
             "| 课程 | 现行 | 待下载 | 待转换 | 转换失败 | 已作废 | 锁定 | 未归档 | 平台最近检查 |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for course_id, manifest in manifests.items():
        c = summarize(manifest)
        checked = (manifest.get("checked_at") or "—")[:16].replace("T", " ")
        lines.append(f"| `{course_id}` | {c['active']} | {c['download']} | {c['convert']} | {c['convert_failed']} | "
                     f"{c['superseded']} | {c['locked']} | {c['wanted']} | {checked} |")
    todo = pending(root)
    abandoned = [t for t in todo if t["stage"] == "convert_abandoned"]
    todo = [t for t in todo if t["stage"] != "convert_abandoned"]
    lines += ["", "## 待处理（自动任务会继续推进）", ""]
    if not todo:
        lines.append("无。")
    for t in todo:
        lines.append(f"- `{t['course']}` · {t['stage']} · {t['category']} · {t['title']}")
    if abandoned:
        lines += ["", f"## 需要人工处理（转换已失败 {CONVERT_ATTEMPTS} 次，不再自动重试）", ""]
        lines += [f"- `{t['course']}` · {t['category']} · {t['title']} · 原件 `{t['path']}`" for t in abandoned]
    lines += ["", "## 校验", ""]
    lines += [f"- 错误：{e}" for e in errors] + [f"- 提醒：{w}" for w in warnings] or ["全部通过。"]
    return "\n".join(lines) + "\n"


def display_title(item):
    """Readable document title: the display name without extension; a replacement version gets a dated suffix."""
    title = re.sub(r"\s+", " ", re.sub(r"\.(pdf|pptx?|docx?)$", "", item["title"], flags=re.I)).strip()
    if item.get("replaces"):
        title += f"（更新版 {item.get('first_seen', '')}）".replace(" ）", "）")
    return title


@contextmanager
def _file_lock(path, blocking=True):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = fcntl.LOCK_EX if blocking else (fcntl.LOCK_EX | fcntl.LOCK_NB)
    with open(path, "a+") as lock:
        fcntl.flock(lock, mode)
        yield


@contextmanager
def sync_lock(root, blocking=True):
    """Serialize manifest updates against a concurrent platform sync run.

    Sync runs pass blocking=False so a second concurrent sync fails fast with
    BlockingIOError; interactive materials.py writes and conversion commits keep
    blocking=True so they wait for an in-flight sync to finish.
    """
    with _file_lock(Path(root) / "materials" / "_sync" / "sync.lock", blocking=blocking):
        yield


@contextmanager
def convert_lock(root, blocking=False):
    """Ensure only one Office-to-PDF conversion run executes at a time."""
    with _file_lock(Path(root) / "materials" / "_sync" / "convert.lock", blocking=blocking):
        yield


def home_relative(path):
    path = str(path)
    home = str(Path.home())
    return "~" + path[len(home):] if path == home or path.startswith(home + "/") else path


def external_refs(root, course_id, manifest):
    """Paths outside the workspace cited by session logs with no matching manifest item."""
    known = [home_relative(i["origin"]["source"]).rstrip("/") for i in manifest.get("items", [])
             if isinstance(i, dict) and isinstance(i.get("origin"), dict) and i["origin"].get("source")]
    refs = []
    for log in sorted((Path(root) / "learning-log" / course_id).glob("*/*.md")):
        try:
            date.fromisoformat(log.name[:10])
        except ValueError:
            continue
        for line in log.read_text(encoding="utf-8").splitlines():
            for match in EXTERNAL_REF.finditer(line):
                cited = home_relative(match.group(0).strip()).rstrip("/")
                if line[match.end():].lstrip("`").startswith(NOT_A_SOURCE):
                    continue
                if not any(k.startswith(cited) or cited.startswith(k) for k in known):
                    refs.append({"log": str(log.relative_to(root)), "path": cited})
    return refs


def add(root, course_id, source, category, title, note=None, fulfills=None):
    """Copy a local file into materials/ and record it; `fulfills` fills a wanted item."""
    source = Path(source).expanduser().resolve()
    if not source.is_file():
        raise ValueError(f"not a file: {source}")
    path = manifest_path(root, course_id)
    manifest = read_json(path)
    digest = sha256(source)
    for item in manifest["items"]:
        if item.get("sha256") == digest:
            raise ValueError(f"already registered as {item['id']}")
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", source.name)
    target = Path(root) / "materials" / course_id / category / name
    if target.exists():
        target = target.with_name(f"{digest[:12]}-{name}")
    target.parent.mkdir(parents=True, exist_ok=True)
    if source != target.resolve():
        shutil.copy2(source, target)
    relative = str(target.relative_to(Path(root)))
    origin = {"kind": "local", "source": home_relative(source), "note": note or "本地添加资料"}
    fields = {"title": title, "category": category, "status": "active", "origin": origin, "path": relative,
              "sha256": digest, "size": target.stat().st_size, "first_seen": today(root).isoformat()}
    if fulfills:
        item = next((i for i in manifest["items"] if i["id"] == fulfills), None)
        if item is None or item["status"] != "wanted":
            raise ValueError(f"{fulfills}: not a wanted item")
        item.update(fields)
    else:
        item = {"id": f"local:{digest[:10]}"} | fields
        manifest["items"].append(item)
    manifest["updated_at"] = now_iso(root)
    write_json(path, manifest)
    return item


def want(root, course_id, title, category, note):
    """Record a source the course is known to need while its file is not in the workspace."""
    path = manifest_path(root, course_id)
    manifest = read_json(path)
    item_id = "local:wanted-" + hashlib.sha256(title.encode("utf-8")).hexdigest()[:8]
    if any(i["id"] == item_id for i in manifest["items"]):
        raise ValueError(f"already recorded as {item_id}")
    item = {"id": item_id, "title": title, "category": category, "status": "wanted",
            "origin": {"kind": "local", "note": note}, "first_seen": today(root).isoformat(), "note": note}
    manifest["items"].append(item)
    manifest["updated_at"] = now_iso(root)
    write_json(path, manifest)
    return item


def list_items(root, course_id, include_all=False):
    manifest = read_json(manifest_path(root, course_id))
    rows = []
    for item in manifest["items"]:
        if include_all or item["status"] in ("active", "reference", "wanted"):
            rows.append({k: item.get(k) for k in ("id", "title", "category", "status", "path")}
                        | {"pdf": readable_pdf(item), "note": item.get("note")})
    result = {"course": course_id, "checked_at": manifest.get("checked_at"), "items": rows}
    unregistered = external_refs(root, course_id, manifest)
    if unregistered:
        result["unregistered"] = unregistered
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=ROOT)
    commands = parser.add_subparsers(dest="command", required=True)
    c = commands.add_parser("check", help="validate all sources.json; --deep also verifies hashes")
    c.add_argument("--deep", action="store_true")
    c.add_argument("--course")
    s = commands.add_parser("status", help="render materials/STATUS.md")
    s.add_argument("--write", action="store_true")
    ls = commands.add_parser("list", help="current materials of one course (what a tutor may cite)")
    ls.add_argument("course")
    ls.add_argument("--all", action="store_true", help="include superseded/locked items")
    p = commands.add_parser("pending", help="items owing a pipeline step")
    p.add_argument("--stage", choices=("download", "convert", "convert_failed", "convert_abandoned"))
    p.add_argument("--course")
    ad = commands.add_parser("add", help="copy a local file into materials/ and register it")
    ad.add_argument("course")
    ad.add_argument("file", type=Path)
    ad.add_argument("--category", choices=CATEGORIES, required=True)
    ad.add_argument("--title", required=True)
    ad.add_argument("--note")
    ad.add_argument("--fulfills", help="id of the wanted item this file satisfies")
    w = commands.add_parser("want", help="record a needed source whose file is not in the workspace yet")
    w.add_argument("course")
    w.add_argument("--category", choices=CATEGORIES, required=True)
    w.add_argument("--title", required=True)
    w.add_argument("--note", required=True, help="what it is needed for and where it can be obtained")
    args = parser.parse_args(argv)
    root = args.root
    if args.command == "check":
        errors, warnings = check(root, args.deep, args.course)
        print(json.dumps({"ok": not errors, "errors": errors, "warnings": warnings}, ensure_ascii=False, indent=2))
        return int(bool(errors))
    if args.command == "status":
        output = render_status(root)
        if args.write:
            (root / "materials").mkdir(exist_ok=True)
            (root / "materials" / "STATUS.md").write_text(output, encoding="utf-8")
            print(json.dumps({"written": "materials/STATUS.md"}))
        else:
            print(output, end="")
        return 0
    if args.command == "list":
        result = list_items(root, args.course, args.all)
    elif args.command == "pending":
        result = pending(root, args.stage, args.course)
    elif args.command == "add":
        with sync_lock(root):
            result = add(root, args.course, args.file, args.category, args.title, args.note, args.fulfills)
    else:
        with sync_lock(root):
            result = want(root, args.course, args.title, args.category, args.note)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(f"materials error: {exc}", file=sys.stderr)
        sys.exit(1)
