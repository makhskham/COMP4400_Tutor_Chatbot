"""Builds the tutor's full-course retrieval index: every PDF in course_pdfs/, plus the
hand-written notes/ files, chunked and embedded once and cached to disk. The live
chatbot (rag.py) just loads this cache; it never re-extracts or re-embeds on its own.

    python build_index.py              # rebuild index/ from everything (OCR for scanned pages)
    python build_index.py --no-ocr     # skip OCR; scanned pages stay unsearchable

Pages with no text layer (scanned quizzes, the sample midterm) are read with Tesseract OCR:
each page is rendered with pdftoppm and recognized once, and the result is cached under
index/ocr_cache/, so later rebuilds only OCR files that are new. Every chunk records the PDF
it came from and its page number, which is what the chat window's slide previews use.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from common import APP_DIR, EMBED_MODEL, EMBED_URL

PROJECT_DIR = APP_DIR
COURSE_DIR = PROJECT_DIR / "course_pdfs"  # the course PDFs, kept inside the project
INDEX_DIR = PROJECT_DIR / "index"
NOTES_DIR = PROJECT_DIR / "notes"
OCR_CACHE = INDEX_DIR / "ocr_cache"

CHUNK_TARGET = 900   # characters; paragraphs are packed up to roughly this size
CHUNK_MAX = 1400     # a single paragraph longer than this is hard-split
OCR_DPI = 200        # rendering resolution for OCR; 200 reads typed and printed scans well
MIN_PAGE_TEXT = 20   # a page with fewer characters than this is treated as having no text layer

# Known exact duplicates, skipped by name if they ever end up under course_pdfs/.
SKIP_DIRS = set()
SKIP_FILES = {"4400_midterm2_review.pdf"}  # byte-identical to Midterm2_Answers.pdf


def nice_name(path: Path) -> str:
    """A short, readable source label for citations, e.g. '12_LLM3_RAG' -> 'LLM3 RAG'."""
    stem = path.stem
    stem = re.sub(r"^\d+_", "", stem)
    stem = re.sub(r"[_\-]+", " ", stem)
    return stem.strip()


# ----------------------------------------------------------------------------- OCR

def find_tesseract():
    """The tesseract executable: $TESSERACT_CMD, then the usual Windows install, then PATH last.
    PATH goes last on purpose: a dev machine can easily have an unrelated, language-data-less
    tesseract (MSYS2's or Git for Windows' own bundled copy, for instance) ahead of the real
    install on PATH, which silently returns empty OCR text instead of erroring."""
    candidates = [os.environ.get("TESSERACT_CMD"),
                  r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                  shutil.which("tesseract")]
    for c in candidates:
        if c and Path(c).exists():
            return c
        if c and shutil.which(c):
            return shutil.which(c)
    return None


def find_poppler():
    """The pdftotext/pdftoppm pair: $POPPLER_DIR (a bin/ folder holding both, for a portable
    install with no installer of its own), else PATH. Unlike Tesseract, Poppler has no standard
    Windows install location, so there's no hardcoded fallback path to try."""
    poppler_dir = os.environ.get("POPPLER_DIR")
    if poppler_dir:
        pdftotext = Path(poppler_dir) / "pdftotext.exe"
        pdftoppm = Path(poppler_dir) / "pdftoppm.exe"
        if pdftotext.exists() and pdftoppm.exists():
            return str(pdftotext), str(pdftoppm)
    pdftotext, pdftoppm = shutil.which("pdftotext"), shutil.which("pdftoppm")
    return (pdftotext, pdftoppm) if pdftotext and pdftoppm else (None, None)


def ocr_page(tesseract, pdftoppm_bin, pdf: Path, page_no: int) -> str:
    """Recognize one PDF page. Cached by file name, size and page, so an unchanged PDF is only
    ever OCRed once."""
    OCR_CACHE.mkdir(parents=True, exist_ok=True)
    key = re.sub(r"[^A-Za-z0-9._-]+", "_", f"{pdf.stem}-{pdf.stat().st_size}-p{page_no}")
    cached = OCR_CACHE / f"{key}.txt"
    if cached.exists():
        return cached.read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        stem = Path(tmp) / "page"
        subprocess.run([pdftoppm_bin, "-f", str(page_no), "-l", str(page_no), "-r", str(OCR_DPI),
                        "-png", "-singlefile", str(pdf), str(stem)], check=True, capture_output=True)
        proc = subprocess.run([tesseract, str(stem.with_suffix(".png")), "stdout"],
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
    text = proc.stdout.strip()
    cached.write_text(text, encoding="utf-8")
    return text


# ----------------------------------------------------------------------------- extraction

def extract_pdf_pages(path: Path, tesseract=None, pdftotext_bin="pdftotext", pdftoppm_bin="pdftoppm"):
    """Per-page text as [(page_number, text, from_ocr)], with pages that are just a prefix of the
    next page dropped (the standard Beamer-overlay pattern: each build of a slide is its own
    page). Page numbers are the real PDF page numbers, so a citation can show the right page.
    Pages with no text layer are OCRed when tesseract is available."""
    proc = subprocess.run([pdftotext_bin, "-layout", str(path), "-"], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    pages = proc.stdout.split("\f")
    if pages and not pages[-1].strip():
        pages = pages[:-1]  # pdftotext ends every page, including the last, with a form feed

    from_ocr = [False] * len(pages)
    if tesseract:
        for i, text in enumerate(pages):
            if len(text.strip()) < MIN_PAGE_TEXT:
                recognized = ocr_page(tesseract, pdftoppm_bin, path, i + 1)
                if recognized:
                    pages[i] = recognized
                    from_ocr[i] = True

    def norm(p):
        return re.sub(r"\s+", " ", p).strip()

    kept = []
    i, n = 0, len(pages)
    while i < n:
        j = i
        while j + 1 < n and norm(pages[j]) and norm(pages[j + 1]).startswith(norm(pages[j])):
            j += 1
        if pages[j].strip():
            kept.append((j + 1, pages[j].strip(), from_ocr[j]))
        i = j + 1
    return kept


def chunk_paragraphs(paragraphs):
    """Pack (page, ocr, paragraph) triples into chunks of roughly CHUNK_TARGET characters, never
    splitting a paragraph unless it alone exceeds CHUNK_MAX. A chunk remembers the page its first
    paragraph is on, and whether any of its text came from OCR. Returns [(text, page, ocr)]."""
    chunks = []
    cur_text, cur_page, cur_ocr = "", None, False

    def flush():
        nonlocal cur_text, cur_page, cur_ocr
        if cur_text:
            chunks.append((cur_text, cur_page, cur_ocr))
        cur_text, cur_page, cur_ocr = "", None, False

    for page, ocr, para in paragraphs:
        if len(para) > CHUNK_MAX:
            flush()
            for i in range(0, len(para), CHUNK_MAX):
                chunks.append((para[i:i + CHUNK_MAX], page, ocr))
            continue
        if cur_text and len(cur_text) + len(para) + 2 > CHUNK_TARGET:
            flush()
        if cur_text:
            cur_text = f"{cur_text}\n\n{para}"
            cur_ocr = cur_ocr or ocr
        else:
            cur_text, cur_page, cur_ocr = para, page, ocr
    flush()
    return chunks


def iter_course_pdfs():
    for path in sorted(COURSE_DIR.rglob("*.pdf")):
        rel = path.relative_to(COURSE_DIR)
        if rel.parts[0] in SKIP_DIRS or path.name in SKIP_FILES:
            continue
        yield path


def iter_notes():
    for path in sorted(NOTES_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        for section in re.split(r"^## ", text, flags=re.M)[1:]:
            title, _, body = section.partition("\n")
            yield f"notes/{path.stem}#{re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')}", \
                  nice_name(path), f"{title.strip()}. {' '.join(body.split())}"


def _latest_source_mtime():
    paths = list(iter_course_pdfs()) + list(NOTES_DIR.glob("*.md"))
    return max((p.stat().st_mtime for p in paths), default=0)


def ensure_index():
    """Build the index now if it's missing, or if any course PDF or notes file is newer than it.
    Safe to call on every app startup: a no-op once the index is already current, so normal
    launches pay only the cost of one stat() call per source file, not a rebuild."""
    chunks_path = INDEX_DIR / "chunks.json"
    vectors_path = INDEX_DIR / "vectors.npy"
    if chunks_path.exists() and vectors_path.exists() and chunks_path.stat().st_mtime >= _latest_source_mtime():
        return
    print("Index missing or out of date; building it now (this can take a few minutes)...", flush=True)
    main()


def embed(texts):
    body = {"model": EMBED_MODEL, "input": texts}
    import urllib.request
    request = urllib.request.Request(EMBED_URL, data=json.dumps(body).encode())
    with urllib.request.urlopen(request, timeout=600) as response:
        return np.array(json.loads(response.read())["embeddings"])


def main():
    pdftotext_bin, pdftoppm_bin = find_poppler()
    if not pdftotext_bin:
        raise RuntimeError(
            "Poppler (pdftotext/pdftoppm) was not found, and the index can't be built without it. "
            "Install it and put it on PATH, or set POPPLER_DIR to the folder holding both .exe files, "
            "then rebuild."
        )

    use_ocr = "--no-ocr" not in sys.argv
    tesseract = find_tesseract() if use_ocr else None
    if use_ocr and not tesseract:
        print("Tesseract was not found, so scanned pages will be skipped. Install it (Windows: "
              "`winget install UB-Mannheim.TesseractOCR`) or set TESSERACT_CMD, then rebuild.\n")

    chunks = []  # [{"id", "source", "text", "file", "page", "ocr"}]

    for cid, source, text in iter_notes():
        chunks.append({"id": cid, "source": source, "text": text, "file": None, "page": None, "ocr": False})

    for path in iter_course_pdfs():
        pages = extract_pdf_pages(path, tesseract, pdftotext_bin, pdftoppm_bin)
        rel = path.relative_to(COURSE_DIR)
        if not pages:
            print(f"  (no extractable text) {rel}")
            continue
        paragraphs = [(page, ocr, p.strip())
                      for page, text, ocr in pages
                      for p in re.split(r"\n\s*\n", text) if p.strip()]
        pieces = chunk_paragraphs(paragraphs)
        label = nice_name(path)
        for i, (text, page, ocr) in enumerate(pieces):
            chunks.append({"id": f"{path.stem}#{i}", "source": label, "text": text,
                           "file": rel.as_posix(), "page": page, "ocr": ocr})
        scanned = sum(1 for _, _, o in pages if o)
        print(f"{rel}: {len(pieces)} chunks" + (f" ({scanned} pages read with OCR)" if scanned else ""))

    print(f"\n{len(chunks)} chunks total, embedding...")
    texts = [c["text"] for c in chunks]
    batch = 64
    vectors = []
    for i in range(0, len(texts), batch):
        vectors.append(embed(texts[i:i + batch]))
        print(f"  embedded {min(i + batch, len(texts))}/{len(texts)}", flush=True)
    vectors = np.concatenate(vectors, axis=0)

    INDEX_DIR.mkdir(exist_ok=True)
    (INDEX_DIR / "chunks.json").write_text(json.dumps(chunks), encoding="utf-8")
    np.save(INDEX_DIR / "vectors.npy", vectors)
    ocr_chunks = sum(1 for c in chunks if c["ocr"])
    print(f"\nwrote {INDEX_DIR / 'chunks.json'} and {INDEX_DIR / 'vectors.npy'} "
          f"({len(chunks)} chunks, {vectors.shape[1]} dims, {ocr_chunks} from OCR)")


if __name__ == "__main__":
    main()
