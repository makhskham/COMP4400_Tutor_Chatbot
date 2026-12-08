# COMP-4400 Tutor

A study buddy for COMP-4400 that runs fully on your machine: Flask + pywebview for the window, Ollama (`qwen3:8b`, `all-minilm`) for the model, and retrieval over your course PDFs and notes.

**[Try the live demo →](https://comp4400-tutor-chatbot.vercel.app)** (deployed on Vercel; see "Deploying" below for how it differs from a local run)

## Presentation

[![Open the interactive presentation](docs/screenshots/presentation_cover.png)](https://makhskham.github.io/COMP4400_Tutor_Chatbot/presentation.html)

**[Open the interactive presentation →](https://makhskham.github.io/COMP4400_Tutor_Chatbot/presentation.html)**

GitHub strips scripts out of rendered READMEs, so the deck can't run inline on this page; the link above opens the real, interactive version (arrow keys or the on-screen buttons move between slides, `N` toggles speaker notes, `F` goes full screen). The source is `docs/presentation.html`, served live by GitHub Pages.

## What's new in this version

- **OCR for scanned PDFs.** Pages with no text layer (scanned quizzes, the sample midterm) are read with Tesseract and become searchable and citable. OCR results are cached, so only new files are processed on a rebuild.
- **Real tools for the course topics.** The model calls exact tools instead of guessing: `weakest_precondition` (Hoare logic), `beta_reduce` (lambda calculus), `trace_prolog` (with and without the cut, built-in `max/3` and `classify/2`), plus the existing mergesort and heap tools. The chat shows each result as a step-through card.
- **Quiz cards with progress.** "Quiz me" and "Another question" are answered by the server with no model call. Questions are multiple choice with an optional hint and a skip. Answers are graded server-side, and the answer and explanation only reach the browser after you answer. A progress strip shows one ring per unit and your streak, saved to SQLite so a new chat keeps it.
- **Citation chips with slide previews.** `[chunk-id]` citations in replies become chips; tapping one shows the actual PDF page (or the text excerpt for notes). Chips are only made for chunks that were really retrieved, so an invented id stays plain text. Scanned sources carry an OCR tag.
- **Suggested-reply chips.** Starter chips, then follow-ups (hint, explain simpler, worked example, quiz me) that act on the topic you're on.
- **Rich rendering.** Fenced `prolog`, `scheme` and `lambda` blocks are syntax-highlighted, and a one-line `{P} C {Q}` becomes a Pre / Statement / Post card.
- **More visual steppers.** Weakest precondition, beta reduction and Prolog search all step forward and back, and the Prolog one has a cut on/off switch.
- **Welcome screen polish.** Click anywhere to start, centered copy, rising white dots, and a sparkle on the winking eye. Typing `\` in the message box inserts `λ`.

## Setup

1. Install Python packages: `pip install -r requirements.txt`
2. Install and start [Ollama](https://ollama.com), then `ollama pull qwen3:8b` and `ollama pull all-minilm`.
3. Install **Poppler** (`pdftotext`, `pdftoppm`; text extraction and OCR both need it) and, for scanned PDFs, **Tesseract**.
   - Windows: `winget install UB-Mannheim.TesseractOCR`, or set `TESSERACT_CMD` to the executable. Poppler binaries need to be on `PATH`, or set `POPPLER_DIR` to the folder holding both `.exe` files.
   - macOS: `brew install poppler tesseract`
   - Linux: `apt install poppler-utils tesseract-ocr`
4. Put your course PDFs in `course_pdfs/` and hand-written notes in `notes/` (see "Adding your own documents" below). The index builds itself the first time you run the app, so this is usually all you need to do.

## Adding your own documents

- Drop PDFs anywhere under `course_pdfs/`; subfolders are fine, every PDF nested inside gets picked up.
- Add hand-written notes as markdown files under `notes/`, one `## heading` per topic so each section becomes its own retrievable chunk.
- Scanned pages with no text layer are OCR'd automatically (needs Poppler and Tesseract, see Setup above); results are cached by page content, so only genuinely new pages cost OCR time on the next build.
- Then just relaunch the app: `server.py` calls `build_index.ensure_index()` on startup, which rebuilds the index whenever a source file is newer than it, and is a no-op otherwise. To build it by hand instead (useful to see OCR progress, or to pre-build before shipping the app to someone else):

  ```
  python build_index.py            # OCR scanned pages
  python build_index.py --no-ocr   # skip OCR; scanned pages stay unsearchable
  ```

## Run

```
python chatbot.py            # desktop window (pywebview)
python chatbot.py --cli      # terminal chat
python server.py             # browser at http://127.0.0.1:5151
python -m unittest discover -s tests
```

To clear saved quiz progress: `python progress.py --reset`.

## Packaging

```
pip install pyinstaller
pyinstaller --onefile --windowed --icon=tutor-icon.ico --name TutorChatbot gui.py
```

This writes `dist/TutorChatbot.exe`. `common.py`'s `APP_DIR` resolves to the real `.exe`'s own
folder when frozen (not PyInstaller's temp extraction folder), so every data folder stays external
to the single-file exe by design. Move `TutorChatbot.exe` out of `dist/` into a folder alongside:

- `static/`
- `notes/`
- `course_pdfs/`, even for someone who will never add a PDF: `slides.py` reads from it to render a
  citation's source page as a thumbnail.
- `index/`, pre-built (`python build_index.py` once before you ship it), so the recipient's first
  launch doesn't need Poppler, Tesseract, or Ollama's embedding model at all, only the chat model.

Whoever runs that folder's `.exe` still needs [Ollama](https://ollama.com) installed with
`ollama pull qwen3:8b` done once; that one dependency can't be bundled into a `.exe`; the model
weights alone are gigabytes. If they'll also drop their own PDFs into `course_pdfs/`, they need
`ollama pull all-minilm`, Poppler, and (for scanned pages) Tesseract too, same as a dev setup. The
app checks whether the index is current on every launch (`server.py` calls
`build_index.ensure_index()`) and rebuilds automatically if it isn't, so a new PDF plus a relaunch
of the `.exe` is enough; no one ever has to run `build_index.py` by hand on the recipient's machine.

## Deploying

The live demo runs on Vercel (`vercel deploy --prod` from this directory, with `api/index.py` and
`vercel.json` wiring `server.py`'s Flask app up as a Function). Ollama can't run on serverless, so
`common.py`'s `DEPLOYED` flag (set from Vercel's own `VERCEL` env var) swaps two things at runtime:

- **Chat**: Groq's free API (`openai/gpt-oss-120b` by default; override with `GROQ_MODEL`) instead
  of local `qwen3:8b`. Needs a `GROQ_API_KEY` environment variable set on the Vercel project. It's
  a different model with different behavior; the report's `qwen3:8b`-specific findings describe
  the local model, not this one.
- **Embeddings**: `fastembed`'s ONNX build of `all-MiniLM-L6-v2`, bundled in `embed_model/` and
  loaded with `local_files_only` so a cold start never reaches out to Hugging Face. Checked by hand
  against Ollama's `all-minilm` output before relying on it (~0.99997 cosine similarity, both
  already unit-normalized), so it searches the existing `index/vectors.npy` without a rebuild.

A few things don't fully carry over to serverless:

- **Quiz progress doesn't persist.** It writes to `/tmp` (the bundle itself is read-only), which is
  wiped whenever Vercel recycles the instance.
- **Multi-turn memory is best-effort.** The conversation lives in one in-process object; if a later
  request lands on a different instance, it won't remember earlier turns.
- **Citation preview thumbnails mostly won't render.** `slides.py` needs Poppler, which isn't on
  Vercel; only the handful already cached in `index/slides/` will show. Everything else falls back
  to a clean 404 instead of an error.

## Layout

| Path | Purpose |
| --- | --- |
| `engine.py` | Chat turn logic: intent chips, retrieval, tool calls, structured reply, quiz routing |
| `server.py` | Flask routes |
| `tools.py` | Exact tools (weakest precondition, beta reduction, Prolog trace, mergesort, heap) |
| `quiz.py`, `progress.py` | Question bank and SQLite progress (`data/progress.sqlite`) |
| `rag.py`, `build_index.py`, `slides.py` | Retrieval, index and OCR build, slide-preview rendering (cached in `index/slides`) |
| `common.py` | Models and tutor policy |
| `static/` | Frontend: `app.js`, `rich.js`, `visuals.js`, `welcome.js`, plus CSS |
| `notes/` | Hand-written course notes, retrieved alongside the PDFs |
| `tests/` | Unit tests, no Ollama or index needed |
| `params_experiment.py` | Temperature/thinking sweep over checkable questions |
| `distill/` | Synthetic data generation, LoRA distillation, teacher/student comparison |
| `gui.py` | pywebview window entry point used by `chatbot.py` |

## HTTP API

`POST /api/send`, `POST /api/quiz/answer`, `POST /api/quiz/skip`, `GET /api/progress`, `GET /api/slide?id=`, `POST /api/reset` (new conversation; progress is kept).

## Investigating the model, not just chatting with it

Two scripts run separately from the live chatbot:

- `params_experiment.py` sweeps temperature and thinking on four checkable questions (two
  Hoare-logic, two heap-trace), logging correctness, token count and wall-clock time per
  setting.
- `distill/` generates synthetic student messages with the 8B teacher, holds one topic out
  entirely, LoRA fine-tunes Qwen3-0.6B on the rest, then compares student and teacher on the
  held-out topic.

`report.md` has the findings from both, plus observations from running the chatbot itself.
`transcripts/` has the saved output each script produced.

## Screenshots

| | |
| --- | --- |
| ![Welcome screen](docs/screenshots/welcome.png) | ![Multi-turn conversation with citations](docs/screenshots/conversation.png) |
| ![Prolog cut trace, stepping through the search](docs/screenshots/prolog_trace.png) | ![Quiz card with progress rings and a streak](docs/screenshots/quiz.png) |

## Notes

- The orb avatar is pure CSS (`static/orb.css`); no image asset to keep in sync with it.
- Fonts load from Google Fonts (Poppins); offline, the app falls back to a system font.
