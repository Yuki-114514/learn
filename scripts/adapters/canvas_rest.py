#!/usr/bin/env python3
"""Canvas LMS REST API v1 reference adapter implementing Adapter Protocol v1.

Zero third-party dependencies (Python 3.9+ stdlib only).
Reads the personal access token exclusively from the environment variable named
in `config/platform.json` (`token_env`, default `CANVAS_API_TOKEN`).
Never persists tokens, signed download URLs, scores, grades, comments, or descriptions.
"""

import argparse
import json
import os
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
import download_guard as DG  # noqa: E402


ADAPTER_NAME = "canvas-rest"
CHANNELS = ("files", "folders", "modules", "assignments", "discussion_topics")
FILE_LINK_RE = re.compile(r"/files/(\d+)")
NEXT_LINK_RE = re.compile(r'<([^>]+)>\s*;\s*rel="next"')
OFFLINE_TYPES = {"none", "on_paper"}
VALID_SUBMISSION_STATES = {"unsubmitted", "submitted", "graded"}


class CanvasAPIError(Exception):
    def __init__(self, message, status=None, transient=False):
        super().__init__(str(message)[:160])
        self.status = status
        self.transient = bool(transient)


def load_config(config_path):
    data = json.loads(Path(config_path).read_text(encoding="utf-8"))
    base_url = str(data.get("base_url") or "").rstrip("/")
    parsed = urlsplit(base_url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("config.base_url must be a valid https:// URL")
    token_env = str(data.get("token_env") or "CANVAS_API_TOKEN").strip()
    hosts = list(data.get("allowed_download_hosts") or [parsed.hostname])
    if parsed.hostname not in [h.lower() for h in hosts if isinstance(h, str)]:
        hosts.append(parsed.hostname)
    return {
        "base_url": base_url,
        "base_host": parsed.hostname.lower(),
        "token_env": token_env,
        "allowed_download_hosts": hosts,
    }


def read_token(token_env):
    token = (os.environ.get(token_env) or "").strip()
    if not token:
        raise CanvasAPIError(
            f"environment variable {token_env} is not set; export it in your terminal before running sync",
            transient=False,
        )
    return token


class CanvasRestClient:
    def __init__(self, cfg, token, opener=None, timeout=45):
        self.base_url = cfg["base_url"]
        self.base_host = cfg["base_host"]
        self.allowed_hosts = DG.normalize_hosts(cfg["allowed_download_hosts"])
        self._token = token
        self.opener = opener or DG.build_safe_opener(self.allowed_hosts)
        self.timeout = timeout

    def _auth_headers(self):
        return {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/json",
            "User-Agent": "learn-public-canvas-rest/1",
        }

    def _get_json_page(self, url):
        DG.check_url(url, {self.base_host})
        req = Request(url, headers=self._auth_headers(), method="GET")
        try:
            with self.opener.open(req, timeout=self.timeout) as resp:
                status = getattr(resp, "status", 200)
                if status != 200:
                    raise CanvasAPIError(f"HTTP {status}", status=status, transient=status >= 500)
                raw = resp.read().decode("utf-8")
                link_hdr = resp.headers.get("Link") if getattr(resp, "headers", None) else ""
        except HTTPError as exc:
            code = exc.code
            exc.close()
            raise CanvasAPIError(f"HTTP {code}", status=code, transient=code in (429, 500, 502, 503, 504)) from None
        except (URLError, TimeoutError, OSError) as exc:
            raise CanvasAPIError(f"network error: {type(exc).__name__}", transient=True) from None
        try:
            payload = json.loads(raw)
        except ValueError:
            raise CanvasAPIError("non-JSON response from Canvas API", transient=False) from None
        next_match = NEXT_LINK_RE.search(link_hdr or "")
        next_url = next_match.group(1) if next_match else None
        if next_url:
            # Never follow pagination links off the configured Canvas host.
            DG.check_url(next_url, {self.base_host})
        return payload, next_url

    def get_paginated(self, path, max_pages=50):
        url = f"{self.base_url}{path}"
        items = []
        pages = 0
        while url and pages < max_pages:
            payload, next_url = self._get_json_page(url)
            if not isinstance(payload, list):
                raise CanvasAPIError("expected JSON array from Canvas API", transient=False)
            items.extend(payload)
            url = next_url
            pages += 1
        return items

    def get_object(self, path):
        payload, _ = self._get_json_page(f"{self.base_url}{path}")
        if not isinstance(payload, dict):
            raise CanvasAPIError("expected JSON object from Canvas API", transient=False)
        return payload

    def download_to(self, url, dest_path, max_bytes=DG.MAX_BYTES):
        DG.check_url(url, self.allowed_hosts)
        req_host = (urlsplit(url).hostname or "").lower()
        headers = self._auth_headers() if req_host == self.base_host else {"User-Agent": "learn-public-canvas-rest/1"}
        req = Request(url, headers=headers, method="GET")
        try:
            with self.opener.open(req, timeout=self.timeout) as resp:
                status = getattr(resp, "status", 200)
                ctype = resp.headers.get_content_type() if getattr(resp, "headers", None) else ""
                if status != 200 or ctype == "text/html":
                    raise CanvasAPIError(f"unexpected download response (HTTP {status})", status=status, transient=status >= 500)
                count = 0
                with open(dest_path, "wb") as out:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        count += len(chunk)
                        if count > max_bytes:
                            raise CanvasAPIError("download exceeds max size limit", transient=False)
                        out.write(chunk)
                return count
        except HTTPError as exc:
            code = exc.code
            exc.close()
            raise CanvasAPIError(f"download HTTP {code}", status=code, transient=code in (429, 500, 502, 503, 504)) from None
        except (URLError, TimeoutError, OSError) as exc:
            raise CanvasAPIError(f"download network error: {type(exc).__name__}", transient=True) from None


def cmd_capabilities():
    return {
        "protocol_version": 1,
        "adapter": ADAPTER_NAME,
        "supports_download_cmd": True,
        "channels": list(CHANNELS),
    }


def cmd_courses(client):
    raw_courses = client.get_paginated("/api/v1/courses?include[]=term&per_page=100")
    out = []
    for c in raw_courses:
        if not isinstance(c, dict) or c.get("id") is None:
            continue
        term = c.get("term") if isinstance(c.get("term"), dict) else {}
        out.append({
            "remote_id": str(c["id"]),
            "name": str(c.get("name") or c.get("course_code") or c["id"]),
            "term": {
                "id": str(term["id"]) if term.get("id") is not None else "",
                "name": str(term.get("name") or ""),
                "start_at": term.get("start_at"),
                "end_at": term.get("end_at"),
            },
        })
    return {"courses": out}


def cmd_materials(client, course_ref, ignored=()):
    ignored_set = set(ignored or ())
    channels = {}
    files_raw = {}
    links = []
    referenced = set()

    def run_channel(name, fn):
        if name in ignored_set:
            channels[name] = {"status": "ignored"}
            return None
        try:
            data = fn()
            channels[name] = {"status": "ok", "count": len(data)}
            return data
        except CanvasAPIError as exc:
            status = "restricted" if exc.status in (401, 403) and name.startswith("folder:") else "error"
            channels[name] = {"status": status, "error": str(exc)[:160]}
            return None

    listed = run_channel("files", lambda: client.get_paginated(f"/api/v1/courses/{course_ref}/files?per_page=100"))
    folders = run_channel("folders", lambda: client.get_paginated(f"/api/v1/courses/{course_ref}/folders?per_page=100"))

    folder_names = {}
    for folder in folders or []:
        if isinstance(folder, dict) and folder.get("id") is not None:
            folder_names[str(folder["id"])] = str(folder.get("full_name") or folder.get("name") or "")

    for f in listed or []:
        if isinstance(f, dict) and f.get("id") is not None:
            files_raw[str(f["id"])] = f

    # Pull extra files from folders whose files_count exceeds what /files listed.
    for folder in folders or []:
        if not isinstance(folder, dict) or folder.get("id") is None:
            continue
        fid = str(folder["id"])
        seen = sum(1 for x in files_raw.values() if str(x.get("folder_id") or "") == fid)
        if int(folder.get("files_count") or 0) > seen:
            extra = run_channel(
                f"folder:{fid}",
                lambda folder_id=fid: client.get_paginated(f"/api/v1/folders/{folder_id}/files?per_page=100"),
            )
            for x in extra or []:
                if isinstance(x, dict) and x.get("id") is not None:
                    files_raw.setdefault(str(x["id"]), x)

    modules = run_channel(
        "modules",
        lambda: client.get_paginated(f"/api/v1/courses/{course_ref}/modules?include[]=items&per_page=100"),
    )
    for mod in modules or []:
        for item in (mod.get("items") or []) if isinstance(mod, dict) else []:
            if isinstance(item, dict) and item.get("type") == "ExternalUrl" and item.get("external_url"):
                links.append({
                    "remote_id": str(item.get("id") or len(links) + 1),
                    "title": str(item.get("title") or item["external_url"]),
                    "url": str(item["external_url"]),
                })

    assignments = run_channel(
        "assignments",
        lambda: client.get_paginated(f"/api/v1/courses/{course_ref}/assignments?per_page=100"),
    )
    for a in assignments or []:
        if isinstance(a, dict):
            referenced.update(FILE_LINK_RE.findall(a.get("description") or ""))

    topics = run_channel(
        "discussion_topics",
        lambda: client.get_paginated(f"/api/v1/courses/{course_ref}/discussion_topics?per_page=100"),
    )
    for t in topics or []:
        if not isinstance(t, dict):
            continue
        referenced.update(FILE_LINK_RE.findall(t.get("message") or ""))
        for att in t.get("attachments") or []:
            if isinstance(att, dict) and att.get("id") is not None:
                files_raw.setdefault(str(att["id"]), att)

    files_out = []
    for fid, f in sorted(files_raw.items()):
        folder_id = str(f.get("folder_id") or "")
        files_out.append({
            "remote_id": fid,
            "title": str(f.get("display_name") or f.get("filename") or fid),
            "size": f.get("size") if isinstance(f.get("size"), int) else None,
            "folder": folder_names.get(folder_id, ""),
            "locked": bool(f.get("locked") or f.get("locked_for_user") or f.get("hidden_for_user")),
            "page_url": f"{client.base_url}/courses/{course_ref}/files/{fid}",
            "download_url": None,
            "updated_at": f.get("updated_at"),
        })

    return {
        "channels": channels,
        "files": files_out,
        "links": links,
        "referenced_file_ids": sorted(referenced),
    }


def cmd_assignments(client, course_ref):
    raw = client.get_paginated(f"/api/v1/courses/{course_ref}/assignments?include[]=submission&per_page=100")
    out = []
    for a in raw:
        if not isinstance(a, dict) or a.get("id") is None:
            continue
        rid = str(a["id"])
        sub = a.get("submission") if isinstance(a.get("submission"), dict) else {}
        wf = sub.get("workflow_state")
        sub_state = wf if wf in VALID_SUBMISSION_STATES else "unknown"
        types = {str(t) for t in (a.get("submission_types") or [])}
        # Only minimal schedule/submission state; scores, grades, comments, and descriptions are dropped.
        out.append({
            "remote_id": rid,
            "name": str(a.get("name") or rid),
            "published": a.get("published") is not False,
            "due_at": a.get("due_at"),
            "lock_at": a.get("lock_at"),
            "submission_state": sub_state,
            "submitted_at": sub.get("submitted_at"),
            "offline": bool(types) and types <= OFFLINE_TYPES,
            "url": f"{client.base_url}/courses/{course_ref}/assignments/{rid}",
        })
    return {"assignments": out}


def cmd_download(client, course_ref, file_ref, dest_path):
    meta = client.get_object(f"/api/v1/courses/{course_ref}/files/{file_ref}")
    download_url = meta.get("url")
    if not isinstance(download_url, str) or not download_url:
        raise CanvasAPIError("file metadata missing download url", transient=False)
    size = client.download_to(download_url, dest_path)
    return {"ok": True, "size": size}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    p_cap = sub.add_parser("capabilities")
    p_cap.add_argument("--config")

    p_courses = sub.add_parser("courses")
    p_courses.add_argument("--config", required=True)

    p_mat = sub.add_parser("materials")
    p_mat.add_argument("--config", required=True)
    p_mat.add_argument("--course-ref", required=True)
    p_mat.add_argument("--ignore-channel", action="append", default=[])

    p_dl = sub.add_parser("download")
    p_dl.add_argument("--config", required=True)
    p_dl.add_argument("--course-ref", required=True)
    p_dl.add_argument("--file-ref", required=True)
    p_dl.add_argument("--dest", required=True)

    p_asg = sub.add_parser("assignments")
    p_asg.add_argument("--config", required=True)
    p_asg.add_argument("--course-ref", required=True)

    args = parser.parse_args(argv)
    try:
        if args.command == "capabilities":
            print(json.dumps(cmd_capabilities(), ensure_ascii=False))
            return 0
        cfg = load_config(args.config)
        token = read_token(cfg["token_env"])
        client = CanvasRestClient(cfg, token)
        if args.command == "courses":
            res = cmd_courses(client)
        elif args.command == "materials":
            res = cmd_materials(client, args.course_ref, ignored=args.ignore_channel)
        elif args.command == "download":
            res = cmd_download(client, args.course_ref, args.file_ref, args.dest)
        else:
            res = cmd_assignments(client, args.course_ref)
        print(json.dumps(res, ensure_ascii=False))
        return 0
    except CanvasAPIError as exc:
        print(json.dumps({"error": str(exc), "transient": exc.transient}, ensure_ascii=False))
        return 1
    except (ValueError, OSError) as exc:
        print(json.dumps({"error": f"{type(exc).__name__}: {str(exc)[:160]}", "transient": False}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
