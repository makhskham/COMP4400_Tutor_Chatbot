"""Renders the PDF page a citation points at, as a small PNG, for the chat window's preview
card. Pages are rendered on first use with pdftoppm (the same Poppler that build_index.py
needs) and cached under index/slides/, so each page is only ever rendered once."""
import re
import subprocess

from common import APP_DIR

PROJECT_DIR = APP_DIR
COURSE_DIR = PROJECT_DIR / "course_pdfs"  # the course PDFs, as in build_index.py
SLIDE_DIR = PROJECT_DIR / "index" / "slides"
RESOLUTION = 80  # dots per inch: sharp enough for a 16:9 card, small enough to load instantly


def _safe(name):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name)


def slide_path(info):
    """The PNG for a chunk's page (rendering it if needed), or None for anything that has no
    page to show: hand-written notes, indexes built before page numbers existed, a missing
    PDF, or a failed render."""
    if not info or not info.get("file") or not info.get("page"):
        return None
    pdf = (COURSE_DIR / info["file"]).resolve()
    if COURSE_DIR.resolve() not in pdf.parents or not pdf.exists():  # never read outside the course folder
        return None
    out = SLIDE_DIR / f"{_safe(pdf.stem)}-{int(info['page'])}.png"
    if out.exists():
        return out
    SLIDE_DIR.mkdir(parents=True, exist_ok=True)
    stem = out.with_suffix("")
    try:
        subprocess.run(
            ["pdftoppm", "-f", str(int(info["page"])), "-l", str(int(info["page"])),
             "-r", str(RESOLUTION), "-png", "-singlefile", str(pdf), str(stem)],
            check=True, capture_output=True, timeout=60,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return out if out.exists() else None
