#!/usr/bin/env python3
"""Convert pending Office originals (.ppt/.pptx/.doc/.docx) to verified PDFs.

Supports pluggable backends:
- `macos-office`: native macOS Microsoft PowerPoint / Word via AppleScript (best layout fidelity).
- `libreoffice`: headless `soffice --convert-to pdf` (cross-platform Linux/WSL/macOS;
  note that LibreOffice can misplace SmartArt diagrams, so spot-check complex slides).
- `auto`: uses `macos-office` when available on macOS; otherwise skips with a prompt to
  opt into `--backend libreoffice` or `--backend none`.
- `none`: skips conversion.

All backends share the same quality checks (`pdfinfo` page count, PPTX visible-slide
count match, first & middle page non-blank check) and stop retrying after 3 failures.
"""

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[0]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import download_guard as DG  # noqa: E402
import materials as M  # noqa: E402


BACKENDS = ("auto", "macos-office", "libreoffice", "none")
LIBREOFFICE_CAVEAT = "LibreOffice 导出含 SmartArt 的 PPTX 可能出现错位，建议抽查关键页。"
STAGING_TIMEOUT = 30

MACOS_APPS = {
    ".ppt": (
        "com.microsoft.Powerpoint",
        "Microsoft PowerPoint.app",
        """
tell application "Microsoft PowerPoint"
  open (POSIX file "{src}")
  set p to active presentation
  save p in (POSIX file "{dst}") as save as PDF
  close p saving no
end tell""",
    ),
    ".doc": (
        "com.microsoft.Word",
        "Microsoft Word.app",
        """
tell application "Microsoft Word"
  open (POSIX file "{src}")
  set d to active document
  if (name of d) is not "{name}" and (name of d) is not "{stem}" then error "active-document-mismatch"
  try
    save as d file name "{dst}" file format format PDF
  on error errMsg number errNum
    try
      close d saving no
    end try
    error errMsg number errNum
  end try
  close d saving no
end tell""",
    ),
}
MACOS_APPS[".pptx"] = MACOS_APPS[".ppt"]
MACOS_APPS[".docx"] = MACOS_APPS[".doc"]


def has_macos_office():
    if sys.platform != "darwin":
        return False
    return (
        Path("/Applications/Microsoft PowerPoint.app").exists()
        or Path("/Applications/Microsoft Word.app").exists()
    )


def resolve_backend(root, explicit=None):
    """Resolve converter backend from CLI flag -> config/platform.json -> 'auto'."""
    chosen = explicit
    if chosen is None:
        cfg_path = Path(root) / "config/platform.json"
        if cfg_path.is_file():
            try:
                cfg = M.read_json(cfg_path)
                conv = cfg.get("converter") if isinstance(cfg, dict) else None
                if isinstance(conv, dict) and conv.get("backend") in BACKENDS:
                    chosen = conv["backend"]
            except ValueError:
                pass
    chosen = chosen or "auto"
    if chosen not in BACKENDS:
        raise ValueError(f"unsupported converter backend: {chosen!r}")
    if chosen == "auto":
        return "macos-office" if has_macos_office() else "unconfigured"
    return chosen


def pdf_pages(path):
    out = subprocess.run(["pdfinfo", str(path)], capture_output=True, text=True, timeout=60)
    match = re.search(r"^Pages:\s+(\d+)", out.stdout, re.M)
    if out.returncode != 0 or not match:
        raise ValueError("pdfinfo-unreadable")
    return int(match.group(1))


def visible_slides(pptx):
    """Count PowerPoint slides excluding those marked hidden (show=\"0\")."""
    with zipfile.ZipFile(pptx) as zf:
        slides = [n for n in zf.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]
        hidden = sum(1 for n in slides if re.search(rb'<p:sld[^>]*\sshow="0"', zf.read(n)[:2000]))
    return len(slides) - hidden


def page_not_blank(pdf, page):
    """Render one page at low resolution in grayscale and require more than two distinct tones."""
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            ["pdftoppm", "-gray", "-r", "20", "-f", str(page), "-l", str(page), str(pdf), f"{tmp}/p"],
            check=True,
            capture_output=True,
            timeout=120,
        )
        pgm = next(Path(tmp).glob("p*.pgm"), None)
        if pgm is None:
            raise ValueError("pdftoppm-no-output")
        image = pgm.read_bytes()
    parts = image.split(b"\n", 3)
    if len(parts) < 4:
        raise ValueError("pdftoppm-invalid-pgm")
    return len(set(parts[3])) > 2


def export_macos_office(src, dst):
    suffix = src.suffix.lower()
    bundle, _, script = MACOS_APPS[suffix]
    work = Path.home() / "Library" / "Containers" / bundle / "Data" / "tmp-convert"
    work.mkdir(parents=True, exist_ok=True)
    staged, out = work / f"in{suffix}", work / "out.pdf"
    for p in (staged, out):
        p.unlink(missing_ok=True)
    try:
        subprocess.run(
            ["cp", "-f", str(src), str(staged)],
            capture_output=True,
            text=True,
            timeout=STAGING_TIMEOUT,
            check=True,
        )
    except subprocess.TimeoutExpired:
        raise ValueError("staging-timeout: blocked copying into Office container") from None
    except subprocess.CalledProcessError as exc:
        raise ValueError(f"staging-failed: {(exc.stderr or '').strip()[:120]}") from None
    try:
        proc = subprocess.run(
            ["osascript", "-e", script.format(src=staged, dst=out, name=staged.name, stem=staged.stem)],
            capture_output=True,
            text=True,
            timeout=600,
        )
        if proc.returncode != 0 or not out.exists():
            raise ValueError(f"export-failed: {proc.stderr.strip()[:120]}")
        shutil.move(str(out), str(dst))
    finally:
        for p in (staged, out):
            p.unlink(missing_ok=True)
    return "powerpoint" if "Powerpoint" in bundle else "word"


def export_libreoffice(src, dst):
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        raise ValueError("libreoffice-not-found")
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        profile = tmp_path / "profile"
        out_dir = tmp_path / "out"
        out_dir.mkdir()
        proc = subprocess.run(
            [
                soffice,
                "--headless",
                f"-env:UserInstallation={profile.as_uri()}",
                "--convert-to", "pdf",
                "--outdir", str(out_dir),
                str(src),
            ],
            capture_output=True,
            text=True,
            timeout=600,
        )
        produced = out_dir / f"{src.stem}.pdf"
        if proc.returncode != 0 or not produced.is_file():
            raise ValueError(f"libreoffice-export-failed: {proc.stderr.strip()[:120]}")
        shutil.move(str(produced), str(dst))
    return "libreoffice"


def convert_one(root, course_id, item, backend):
    src = M.resolve(root, item["path"])
    suffix = src.suffix.lower()
    if suffix not in M.OFFICE:
        raise ValueError(f"unsupported-office-suffix: {suffix}")
    with tempfile.TemporaryDirectory() as tmp:
        raw_pdf = Path(tmp) / "out.pdf"
        if backend == "macos-office":
            method = export_macos_office(src, raw_pdf)
        elif backend == "libreoffice":
            method = export_libreoffice(src, raw_pdf)
        else:
            raise ValueError(f"invalid backend: {backend}")
        pages = pdf_pages(raw_pdf)
        if suffix == ".pptx":
            expected = visible_slides(src)
            if pages != expected:
                raise ValueError(f"page-count {pages} != visible slides {expected}")
        if pages < 1 or not page_not_blank(raw_pdf, 1) or not page_not_blank(raw_pdf, (pages + 1) // 2):
            raise ValueError("blank-page-sample")
        target_dir = Path(root) / "materials" / course_id / "_derived"
        target_dir.mkdir(parents=True, exist_ok=True)
        id_suffix = item["id"].split(":", 1)[1] if ":" in item["id"] else item["id"]
        stem = DG.safe_name(M.display_title(item))
        target = target_dir / f"{DG.safe_id_prefix(id_suffix)}-{stem}.pdf"
        shutil.move(str(raw_pdf), str(target))
        derived = {
            "path": target.resolve().relative_to(Path(root).resolve()).as_posix(),
            "sha256": M.sha256(target),
            "pages": pages,
            "method": method,
            "source_sha256": item.get("sha256"),
            "checked_at": M.now_iso(root),
            "checks": "page count vs visible slides; first/middle page non-blank",
        }
        if backend == "libreoffice":
            derived["warning"] = LIBREOFFICE_CAVEAT
        return derived


def run(root=ROOT, course=None, backend=None):
    root = Path(root)
    resolved = resolve_backend(root, explicit=backend)
    if resolved in ("none", "unconfigured"):
        summary = {"ok": True, "backend": resolved, "results": []}
        if resolved == "unconfigured":
            summary["note"] = (
                "未检测到 macOS Microsoft Office；如需在 Linux/WSL 或无 Office 环境下转换，"
                "请显式传 --backend libreoffice（或在 config/platform.json 设置 converter.backend），"
                + LIBREOFFICE_CAVEAT
            )
        return summary
    results = []
    tasks = M.pending(root, "convert", course) + M.pending(root, "convert_failed", course)
    for task in tasks:
        path = M.manifest_path(root, task["course"])
        manifest = M.read_json(path)
        item = next(i for i in manifest["items"] if i["id"] == task["id"])
        try:
            derived = convert_one(root, task["course"], item, resolved)
            entry = {"id": item["id"], "status": "converted", "pages": derived["pages"], "backend": resolved}
            if resolved == "libreoffice":
                entry["warning"] = LIBREOFFICE_CAVEAT
            results.append(entry)
        except (ValueError, OSError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
            previous = item.get("derived") or {}
            attempts = previous.get("attempts", 1 if previous.get("error") else 0) + 1
            derived = {"error": str(exc)[:200], "checked_at": M.now_iso(root), "attempts": attempts}
            results.append({"id": item["id"], "status": "failed", "attempts": attempts, "error": str(exc)[:200]})
        with M.sync_lock(root):
            fresh = M.read_json(path)
            target = next((i for i in fresh["items"] if i["id"] == task["id"]), None)
            if target is not None:
                target["derived"] = derived
                fresh["updated_at"] = M.now_iso(root)
                M.write_json(path, fresh)
    return {"ok": True, "backend": resolved, "results": results}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--course", help="limit conversion to one course_id")
    parser.add_argument("--backend", choices=BACKENDS, help="override converter backend")
    args = parser.parse_args(argv)
    try:
        with M.convert_lock(args.root, blocking=False):
            summary = run(args.root, course=args.course, backend=args.backend)
    except BlockingIOError:
        print(json.dumps({"ok": False, "error": "another conversion is running"}, ensure_ascii=False))
        return 2
    except (ValueError, OSError) as exc:
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:200]}"}, ensure_ascii=False))
        return 1
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
