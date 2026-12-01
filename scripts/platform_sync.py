#!/usr/bin/env python3
"""Platform-agnostic course materials sync engine (Adapter Protocol v1).

Discovers active-term courses, collects materials across adapter channels,
applies classification/superseding/version-history rules, safely downloads
verified originals, and records results in `curriculum/<course-id>/sources.json`.

Signed download URLs stay in memory only and are stripped before writing.
Default mode is a dry run; pass `--apply` to download files and update manifests.
"""

import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[0]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import download_guard as DG  # noqa: E402
import materials as M  # noqa: E402


DEFAULT_CONFIG_REL = "config/platform.json"
RETRY_DELAY = 3
TRANSIENT_RE = re.compile(r"timed out|error sending request|connection closed|temporarily unavailable", re.I)
DIGITS_RE = re.compile(r"^[0-9]+$")
SENSITIVE_QUERY_RE = re.compile(r"(?:^|[?&])(?:verifier|token|access_token|signature|sig|auth)=", re.I)


class AdapterError(Exception):
    def __init__(self, message, transient=False):
        super().__init__(str(message)[:160])
        self.transient = bool(transient)


def parse_time(value, root=ROOT):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"expected ISO-8601 datetime string: {value!r}")
    iso = value[:-1] + "+00:00" if value.endswith("Z") else value
    dt = datetime.fromisoformat(iso)
    tz = M.get_tz(root)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=tz)
    return dt.astimezone(tz)


def load_platform_config(root=ROOT, config_path=None):
    """Load and validate instance platform configuration (default: config/platform.json)."""
    path = Path(config_path) if config_path else (Path(root) / DEFAULT_CONFIG_REL)
    if not path.is_file():
        raise ValueError(
            f"platform config not found: {path}. "
            "Copy system/platform.template.json to config/platform.json first (see docs/ADAPTER-GUIDE.md)."
        )
    data = M.read_json(path)
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError(f"{path}: expected object with schema_version == 1")
    adapter = data.get("adapter")
    if not isinstance(adapter, str) or not re.fullmatch(r"[a-z0-9-]+", adapter):
        raise ValueError(f"{path}: adapter must be a non-empty lowercase slug ([a-z0-9-]+)")
    command = data.get("command")
    if not isinstance(command, list) or not command or not all(isinstance(c, str) and c.strip() for c in command):
        raise ValueError(f"{path}: command must be a non-empty array of strings")
    hosts = data.get("allowed_download_hosts") or []
    if not isinstance(hosts, list) or not all(isinstance(h, str) and h.strip() for h in hosts):
        raise ValueError(f"{path}: allowed_download_hosts must be an array of hostnames")
    return path, data


class AdapterClient:
    """Subprocess CLI client speaking Adapter Protocol v1 over stdout JSON."""

    def __init__(self, command, config_path, cwd=ROOT, timeout=180, retry_delay=RETRY_DELAY):
        self.command = list(command)
        self.config_path = Path(config_path)
        self.cwd = Path(cwd)
        self.timeout = timeout
        self.retry_delay = retry_delay

    def _run_once(self, subcommand, extra_args):
        argv = [*self.command, subcommand, "--config", str(self.config_path), *extra_args]
        proc = subprocess.run(argv, cwd=str(self.cwd), capture_output=True, text=True, timeout=self.timeout)
        try:
            data = json.loads(proc.stdout)
        except ValueError:
            hint = (proc.stderr or "").strip()[:120]
            msg = f"non-json output (exit {proc.returncode})" + (f": {hint}" if hint else "")
            raise AdapterError(msg, transient=bool(TRANSIENT_RE.search(hint))) from None
        if isinstance(data, dict) and data.get("error"):
            err = str(data["error"])[:160]
            transient = bool(data.get("transient")) or bool(TRANSIENT_RE.search(err))
            raise AdapterError(err, transient=transient)
        if proc.returncode != 0:
            raise AdapterError(f"adapter exited {proc.returncode}", transient=False)
        if not isinstance(data, dict):
            raise AdapterError("adapter stdout must be a JSON object", transient=False)
        return data

    def call(self, subcommand, *extra_args):
        try:
            return self._run_once(subcommand, list(extra_args))
        except subprocess.TimeoutExpired:
            pass
        except AdapterError as exc:
            if not exc.transient:
                raise
        if self.retry_delay > 0:
            time.sleep(self.retry_delay)
        try:
            return self._run_once(subcommand, list(extra_args))
        except subprocess.TimeoutExpired as exc:
            raise AdapterError(f"adapter {subcommand} timed out", transient=True) from exc

    def capabilities(self):
        data = self.call("capabilities")
        if data.get("protocol_version") != 1:
            raise AdapterError(f"unsupported adapter protocol_version: {data.get('protocol_version')!r}")
        return data

    def courses(self):
        data = self.call("courses")
        courses = data.get("courses")
        if not isinstance(courses, list):
            raise AdapterError("courses response missing array 'courses'")
        return courses

    def materials(self, course_ref, ignored=()):
        args = ["--course-ref", str(course_ref)]
        for ch in ignored:
            args += ["--ignore-channel", str(ch)]
        return self.call("materials", *args)

    def download(self, course_ref, file_ref, dest_path):
        return self.call(
            "download",
            "--course-ref", str(course_ref),
            "--file-ref", str(file_ref),
            "--dest", str(dest_path),
        )

    def assignments(self, course_ref):
        data = self.call("assignments", "--course-ref", str(course_ref))
        items = data.get("assignments")
        if not isinstance(items, list):
            raise AdapterError("assignments response missing array 'assignments'")
        return items


def current_term_courses(courses, on, root=ROOT):
    """Return courses whose term [start_at, end_at] contains `on`; refuse overlapping active terms."""
    selected = []
    for c in courses:
        term = c.get("term") or {}
        if not term.get("start_at") or not term.get("end_at"):
            continue
        start = parse_time(term["start_at"], root).date()
        end = parse_time(term["end_at"], root).date()
        if start <= on <= end:
            selected.append(c)
    terms = {str(c["term"]["id"]) for c in selected if (c.get("term") or {}).get("id") is not None}
    if len(terms) > 1:
        raise ValueError(f"overlapping active terms {sorted(terms)}; refusing to guess")
    return selected


def guess_category(name, folder=""):
    text = f"{folder}/{name}"
    suffix = Path(name).suffix.lower()
    if "教材" in text or "课本" in text or "textbook" in text.lower():
        return "教材"
    if "作业" in text or "习题" in text or re.search(r"\b(?:hw|homework|assignment)\b", text, re.I):
        return "作业"
    if suffix in {".ppt", ".pptx"} or re.search(r"课件|讲义|第.{1,3}[章讲]|lecture|slides|chapter", text, re.I):
        return "讲义"
    if suffix in {".pdf", ".doc", ".docx", ".epub"}:
        return "参考资料"
    return "其他"


def _check_supersede_by_id(remote_id, threshold):
    """Compare remote_id < threshold ONLY when both are pure ASCII digit strings.

    Non-numeric string IDs must not be compared lexicographically; skip the rule and emit a warning.
    """
    if threshold is None:
        return False, None
    rid = str(remote_id).strip()
    thr = str(threshold).strip()
    if DIGITS_RE.fullmatch(rid) and DIGITS_RE.fullmatch(thr):
        return int(rid) < int(thr), None
    return (
        False,
        f"policy.supersede_new_ids_below ({thr!r}) skipped for non-numeric remote_id {rid!r}; "
        "use policy.supersede_before_date (YYYY-MM-DD) for non-numeric platform IDs",
    )


def _safe_page_url(url):
    """Persist only credential-free HTTPS page URLs (strip/skip signed or token-bearing query URLs)."""
    if not isinstance(url, str) or not url.startswith("https://"):
        return None
    if SENSITIVE_QUERY_RE.search(url):
        return None
    return url


def merge(manifest, adapter_name, course, payload, on, root=ROOT, declared_channels=()):
    """Upsert adapter facts into one course manifest; never deletes existing items."""
    report = {
        "new": [],
        "changed": [],
        "missing_remote": [],
        "referenced_unlisted": [],
        "warnings": [],
    }
    policy = manifest.get("policy") or {}
    channels = payload.get("channels") or {}
    raw_files = payload.get("files") or []
    raw_links = payload.get("links") or []
    raw_referenced = payload.get("referenced_file_ids") or []
    items = {i["id"]: i for i in manifest["items"]}
    files_by_id = {}
    for f in raw_files:
        rid = str(f["remote_id"])
        files_by_id[rid] = f

    warned_non_numeric = False
    for rid, f in files_by_id.items():
        key = f"{adapter_name}:{rid}"
        title = str(f["title"])
        locked = bool(f.get("locked"))
        item = items.get(key)
        if item is None:
            category = guess_category(title, f.get("folder") or "")
            for pattern, forced in policy.get("category_rules", []):
                if re.search(pattern, title):
                    category = forced
            status = "locked" if locked else "active"
            if "supersede_new_ids_below" in policy and policy["supersede_new_ids_below"] is not None:
                should_sup, warning = _check_supersede_by_id(rid, policy["supersede_new_ids_below"])
                if warning and not warned_non_numeric:
                    report["warnings"].append(warning)
                    warned_non_numeric = True
                if should_sup:
                    status = "superseded"
            before_date = policy.get("supersede_before_date")
            if status == "active" and isinstance(before_date, str) and f.get("updated_at"):
                try:
                    if parse_time(f["updated_at"], root).date().isoformat() < before_date:
                        status = "superseded"
                except ValueError:
                    pass
            origin = {"kind": "platform_file", "adapter": adapter_name, "remote_id": rid}
            page_url = _safe_page_url(f.get("page_url"))
            if page_url:
                origin["url"] = page_url
            item = {
                "id": key,
                "title": title,
                "category": category,
                "status": status,
                "origin": origin,
                "first_seen": on,
            }
            if status == "superseded":
                item["note"] = policy.get("reason", "课程策略判定为旧资料")
            manifest["items"].append(item)
            items[key] = item
            report["new"].append(key)
        else:
            if item["status"] == "locked" and not locked:
                item["status"] = "active"
                report["changed"].append(key)
            elif item["status"] == "missing_remote":
                item["status"] = "active"
                report["changed"].append(key)
            remote_size = f.get("size")
            if item.get("size") and isinstance(remote_size, int) and remote_size != item["size"] and item.get("path"):
                # Same remote ID, changed size: archive prior local snapshot in history and re-download.
                item.setdefault("history", []).append(
                    {k: item.get(k) for k in ("path", "sha256", "size")} | {"replaced_on": on}
                )
                for k in ("path", "sha256", "size", "derived"):
                    item.pop(k, None)
                report["changed"].append(key)
        item["remote"] = {
            "size": f.get("size"),
            "folder": f.get("folder") or None,
            "last_seen": on,
        }
        # Runtime-only download URL; stripped before writing sources.json.
        item["_download_url"] = f.get("download_url")

    for link in raw_links:
        lrid = str(link["remote_id"])
        key = f"url:{adapter_name}-link-{DG.safe_id_prefix(lrid)}"
        if key not in items:
            safe_url = _safe_page_url(link.get("url")) or str(link.get("url") or "")
            if not safe_url or SENSITIVE_QUERY_RE.search(safe_url):
                continue
            item = {
                "id": key,
                "title": str(link.get("title") or safe_url),
                "category": "参考资料",
                "status": "reference",
                "origin": {"kind": "platform_link", "adapter": adapter_name, "url": safe_url},
                "first_seen": on,
            }
            manifest["items"].append(item)
            items[key] = item
            report["new"].append(key)

    # Channel failure isolation: only mark active items missing_remote when all file-contributing channels succeeded.
    file_channels_complete = (
        channels.get("files", {}).get("status") == "ok"
        and channels.get("folders", {}).get("status") != "error"
        and channels.get("discussion_topics", {}).get("status") != "error"
        and not any(
            name.startswith("folder:") and isinstance(ch, dict) and ch.get("status") == "error"
            for name, ch in channels.items()
        )
    )
    if file_channels_complete:
        for item in manifest["items"]:
            origin = item.get("origin") or {}
            if (
                origin.get("kind") == "platform_file"
                and origin.get("adapter") == adapter_name
                and str(origin.get("remote_id")) not in files_by_id
                and item["status"] == "active"
            ):
                item["status"] = "missing_remote"
                item["note"] = f"{on} 起平台列表不可见；本地副本保留"
                report["missing_remote"].append(item["id"])
        for item in manifest["items"]:
            if item["id"] in report["missing_remote"]:
                newer = next(
                    (
                        items[k]
                        for k in report["new"]
                        if items[k]["title"] == item["title"] and items[k]["status"] == "active"
                    ),
                    None,
                )
                if newer:
                    item["status"] = "superseded"
                    item["superseded_by"] = newer["id"]
                    item["note"] = f"{on} 平台以 {newer['id']} 替换"
                    newer["replaces"] = item["id"]

    report["referenced_unlisted"] = sorted(str(i) for i in raw_referenced if str(i) not in files_by_id)
    manifest["channels"] = channels
    term = course["term"]
    platform_meta = {
        "adapter": adapter_name,
        "course_id": str(course["remote_id"]),
        "name": str(course["name"]),
        "term_id": str(term["id"]),
        "term_name": str(term.get("name") or term["id"]),
        "term_start": str(term["start_at"]),
        "term_end": str(term["end_at"]),
    }
    if declared_channels:
        platform_meta["channels"] = list(declared_channels)
    manifest["platform"] = platform_meta
    if channels.get("files", {}).get("status") == "ok":
        manifest["checked_at"] = M.now_iso(root)
    return report


def fetch_pending(root, course_id, manifest, client, allowed_hosts, supports_download_cmd=False, opener=None):
    """Download pending platform_file items safely via adapter download command or direct HTTPS guard."""
    results = []
    remote_course_id = str((manifest.get("platform") or {}).get("course_id") or "")
    for item in manifest["items"]:
        if M.stage(item) != "download" or item.get("download_skipped"):
            continue
        size = (item.get("remote") or {}).get("size")
        if isinstance(size, int) and size > DG.MAX_BYTES:
            item["download_skipped"] = "too-large"
            results.append((item["id"], "too-large"))
            continue
        if Path(item["title"]).suffix.lower() not in DG.EXTENSIONS:
            item["download_skipped"] = "unsupported-format"
            results.append((item["id"], "unsupported-format"))
            continue
        directory = Path(root) / "materials" / course_id / item["category"]
        directory.mkdir(parents=True, exist_ok=True)
        url = item.get("_download_url")
        remote_id = str(item["origin"]["remote_id"])
        try:
            if supports_download_cmd and not url:
                temp = None
                try:
                    with tempfile.NamedTemporaryFile(dir=directory, prefix=".adp-", delete=False) as handle:
                        temp = Path(handle.name)
                    client.download(remote_course_id, remote_id, temp)
                    got = DG.finalize_temp_file(
                        temp,
                        remote_id=remote_id,
                        display_name=item["title"],
                        directory=directory,
                        expected_size=size if isinstance(size, int) and size > 0 else None,
                    )
                finally:
                    if temp is not None:
                        temp.unlink(missing_ok=True)
            elif url:
                got = DG.download_file(
                    {
                        "remote_id": remote_id,
                        "title": item["title"],
                        "size": size if isinstance(size, int) and size > 0 else None,
                        "download_url": url,
                    },
                    directory,
                    allowed_hosts=allowed_hosts,
                    opener=opener,
                )
            else:
                results.append((item["id"], "no-fresh-url"))
                continue
        except DG.DownloadError as exc:
            results.append((item["id"], f"failed:{exc}"))
            continue
        except Exception as exc:
            # Never persist raw exception text that could echo a signed URL.
            results.append((item["id"], f"failed:{type(exc).__name__}"))
            continue
        if got["status"] == "unsupported-format":
            item["download_skipped"] = "unsupported-format"
        else:
            item.update(
                path=Path(got["path"]).resolve().relative_to(Path(root).resolve()).as_posix(),
                sha256=got["sha256"],
                size=got["size"],
            )
            duplicate = next(
                (o["id"] for o in manifest["items"] if o is not item and o.get("sha256") == got["sha256"]),
                None,
            )
            if duplicate:
                item["no_convert"] = True
                item["note"] = f"与 {duplicate} 内容相同（sha256 一致）"
        results.append((item["id"], got["status"]))
    return results


def strip_runtime(manifest, root=ROOT):
    for item in manifest["items"]:
        item.pop("_download_url", None)
    manifest["updated_at"] = M.now_iso(root)
    return manifest


def sync(root=ROOT, config_path=None, apply=False, only=None, client=None, opener=None, on=None):
    root = Path(root)
    cfg_path, cfg = load_platform_config(root, config_path)
    adapter_name = cfg["adapter"]
    allowed_hosts = cfg.get("allowed_download_hosts") or []
    client = client or AdapterClient(cfg["command"], cfg_path, cwd=root)
    caps = client.capabilities()
    supports_download_cmd = bool(caps.get("supports_download_cmd"))
    declared_channels = caps.get("channels") or ()
    on = on or M.today(root)
    courses = current_term_courses(client.courses(), on, root=root)
    if not courses:
        raise ValueError("no platform course is in an active term on " + on.isoformat())
    manifests = M.load_all(root)
    by_remote = {
        (m["platform"]["adapter"], str(m["platform"]["course_id"])): cid
        for cid, m in manifests.items()
        if isinstance(m.get("platform"), dict)
    }
    summary = {
        "ok": True,
        "adapter": adapter_name,
        "checked_at": M.now_iso(root),
        "term": str((courses[0].get("term") or {}).get("name") or (courses[0].get("term") or {}).get("id") or ""),
        "apply": bool(apply),
        "courses": {},
        "unregistered": [],
    }
    opener = opener or (DG.build_safe_opener(allowed_hosts) if allowed_hosts else None)
    for course in courses:
        remote_id = str(course["remote_id"])
        cid = by_remote.get((adapter_name, remote_id))
        if cid is None:
            summary["unregistered"].append({"remote_id": remote_id, "name": str(course.get("name") or remote_id)})
            continue
        if only and cid != only:
            continue
        manifest = manifests[cid]
        ignored = (manifest.get("policy") or {}).get("ignore_channels", [])
        payload = client.materials(remote_id, ignored=ignored)
        report = merge(
            manifest,
            adapter_name,
            course,
            payload,
            on.isoformat(),
            root=root,
            declared_channels=declared_channels,
        )
        if apply:
            report["downloads"] = fetch_pending(
                root,
                cid,
                manifest,
                client,
                allowed_hosts=allowed_hosts,
                supports_download_cmd=supports_download_cmd,
                opener=opener,
            )
            M.write_json(M.manifest_path(root, cid), strip_runtime(manifest, root))
        channels = payload.get("channels") or {}
        report["channel_errors"] = {
            k: v.get("error", "") for k, v in channels.items() if isinstance(v, dict) and v.get("status") == "error"
        }
        report["restricted"] = sorted(
            k for k, v in channels.items() if isinstance(v, dict) and v.get("status") == "restricted"
        )
        summary["courses"][cid] = report
    summary["inactive_term_manifests"] = sorted(
        cid
        for cid, m in manifests.items()
        if isinstance(m.get("platform"), dict)
        and m["platform"].get("adapter") == adapter_name
        and not M.term_active(m["platform"], on=on, root=root)
    )
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--config", help="path to platform config JSON (default: <root>/config/platform.json)")
    parser.add_argument("--apply", action="store_true", help="download pending files and update sources.json")
    parser.add_argument("--course", help="limit sync to one local course_id")
    parser.add_argument("--on", help="override date YYYY-MM-DD for term filtering")
    args = parser.parse_args(argv)
    on = datetime.fromisoformat(args.on).date() if args.on else None
    try:
        with M.sync_lock(args.root, blocking=False):
            summary = sync(args.root, config_path=args.config, apply=args.apply, only=args.course, on=on)
            if args.apply:
                stamp = datetime.now(M.get_tz(args.root)).strftime("%Y-%m-%d-%H%M%S")
                log_path = Path(args.root) / "materials" / "_sync" / "log" / f"{stamp}.json"
                M.write_json(log_path, summary)
    except BlockingIOError:
        print(json.dumps({"ok": False, "error": "another sync is running"}, ensure_ascii=False))
        return 2
    except (ValueError, AdapterError, OSError, subprocess.TimeoutExpired) as exc:
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:200]}"}, ensure_ascii=False))
        return 1
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
