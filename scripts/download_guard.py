#!/usr/bin/env python3
"""Safe file download and verification guard for course materials.

Signed download URLs never leave memory and are never included in error messages.
Both direct HTTP downloads and adapter-staged temporary files pass through the
same extension, size, anti-HTML, PDF magic, SHA-256, and exclusive-link checks
so local edits (such as handwritten PDF annotations) are never overwritten.
"""

import hashlib
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener


MAX_BYTES = 200 * 1024 * 1024
EXTENSIONS = {
    ".pdf", ".ppt", ".pptx", ".doc", ".docx", ".txt", ".epub",
    ".xls", ".xlsx", ".jpg", ".jpeg", ".png", ".zip",
}
HTML_SNIFF = re.compile(rb"^\s*(?:<!doctype\s+html|<html[\s>])", re.I)


class DownloadError(ValueError):
    """Fixed, URL-free diagnostic code safe to persist in sync logs."""


def safe_name(value):
    cleaned = re.sub(r'[\\/:*?"<>|\x00-\x1f\x7f]', "_", str(value)).strip(" .")
    return cleaned[:90] or "unnamed"


def safe_id_prefix(remote_id):
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", str(remote_id)).strip("._-")
    return cleaned[:64] or "item"


def normalize_hosts(allowed_hosts):
    hosts = set()
    for host in allowed_hosts or ():
        if isinstance(host, str) and host.strip():
            hosts.add(host.strip().lower())
    return hosts


def check_url(url, allowed_hosts):
    """Allow only HTTPS URLs on port 443 whose host is in allowed_hosts, with no credentials."""
    hosts = normalize_hosts(allowed_hosts)
    if not isinstance(url, str) or not url or not hosts:
        raise DownloadError("download-host-not-allowed")
    parsed = urlsplit(url)
    host = (parsed.hostname or "").lower()
    if (
        parsed.scheme != "https"
        or host not in hosts
        or parsed.port not in (None, 443)
        or parsed.username
        or parsed.password
    ):
        raise DownloadError("download-host-not-allowed")


class AllowedHostRedirect(HTTPRedirectHandler):
    """Enforce allowed_hosts on redirects and strip Authorization/Cookie when crossing hosts."""

    def __init__(self, allowed_hosts):
        super().__init__()
        self.allowed_hosts = normalize_hosts(allowed_hosts)

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl, self.allowed_hosts)
        new_req = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new_req is None:
            return None
        old_host = (urlsplit(req.full_url).hostname or "").lower()
        new_host = (urlsplit(newurl).hostname or "").lower()
        if old_host != new_host:
            for key in list(new_req.headers):
                if key.lower() in ("authorization", "cookie"):
                    new_req.remove_header(key)
            for key in list(new_req.unredirected_hdrs):
                if key.lower() in ("authorization", "cookie"):
                    new_req.unredirected_hdrs.pop(key, None)
        return new_req


def build_safe_opener(allowed_hosts):
    return build_opener(AllowedHostRedirect(allowed_hosts))


def _sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def finalize_temp_file(temp_path, remote_id, display_name, directory, expected_size=None, max_bytes=MAX_BYTES):
    """Verify a staged temporary file and place it into `directory` via exclusive os.link."""
    temp = Path(temp_path)
    directory = Path(directory)
    suffix = Path(display_name).suffix.lower()
    if suffix not in EXTENSIONS:
        return {"status": "unsupported-format"}
    if temp.is_symlink() or not temp.is_file():
        raise DownloadError("missing-temp-file")
    actual_size = temp.stat().st_size
    if actual_size <= 0 or actual_size > max_bytes:
        raise DownloadError("invalid-or-too-large-size")
    if expected_size is not None:
        if type(expected_size) is not int or expected_size <= 0 or expected_size > max_bytes:
            raise DownloadError("invalid-or-too-large-size")
        if actual_size != expected_size:
            raise DownloadError("size-mismatch")
    digest = hashlib.sha256()
    with temp.open("rb") as stream:
        head = stream.read(65536)
        if HTML_SNIFF.match(head[:512]):
            raise DownloadError("unexpected-html-content")
        if suffix == ".pdf" and not head.startswith(b"%PDF-"):
            raise DownloadError("not-a-pdf")
        digest.update(head)
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)
    sha = digest.hexdigest()
    directory.mkdir(parents=True, exist_ok=True)
    stem = safe_name(Path(display_name).stem)
    prefix = safe_id_prefix(remote_id)
    target = directory / f"{prefix}-{sha[:12]}-{stem}{suffix}"
    if target.exists() or target.is_symlink():
        if target.is_symlink() or _sha256_file(target) != sha:
            raise DownloadError("local-file-changed-preserved")
        status = "unchanged"
    else:
        try:
            # Exclusive create preserves existing local files, including handwritten annotations.
            os.link(temp, target)
            status = "downloaded"
        except FileExistsError:
            if target.is_symlink() or _sha256_file(target) != sha:
                raise DownloadError("local-file-changed-preserved")
            status = "unchanged"
    return {"status": status, "path": str(target), "sha256": sha, "size": actual_size}


def download_file(file_info, directory, allowed_hosts, opener=None, max_bytes=MAX_BYTES, timeout=45):
    """Safely download one platform file from an HTTPS allowlisted URL and verify its contents."""
    url = file_info.get("download_url")
    remote_id = file_info["remote_id"]
    display_name = file_info["title"]
    expected_size = file_info.get("size")
    check_url(url, allowed_hosts)
    suffix = Path(display_name).suffix.lower()
    if suffix not in EXTENSIONS:
        return {"status": "unsupported-format"}
    if expected_size is not None:
        if type(expected_size) is not int or not 0 < expected_size <= max_bytes:
            raise DownloadError("invalid-or-too-large-size")
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    opener = opener or build_safe_opener(allowed_hosts)
    temp = None
    try:
        with opener.open(url, timeout=timeout) as response:
            status_code = getattr(response, "status", 200)
            content_type = response.headers.get_content_type() if getattr(response, "headers", None) else ""
            if status_code != 200 or content_type == "text/html":
                raise DownloadError("unexpected-download-response")
            with tempfile.NamedTemporaryFile(dir=directory, prefix=".dl-", delete=False) as output:
                temp = Path(output.name)
                count = 0
                limit = expected_size if expected_size is not None else max_bytes
                while True:
                    chunk = response.read(65536)
                    if not chunk:
                        break
                    count += len(chunk)
                    if count > limit:
                        raise DownloadError("size-exceeded")
                    output.write(chunk)
        return finalize_temp_file(
            temp,
            remote_id=remote_id,
            display_name=display_name,
            directory=directory,
            expected_size=expected_size,
            max_bytes=max_bytes,
        )
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
