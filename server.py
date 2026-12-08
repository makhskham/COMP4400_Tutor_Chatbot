"""The chatbot's Flask backend: serves the chat UI and wraps one TutorSession behind a few
endpoints. Not meant to be exposed beyond localhost."""
from flask import Flask, jsonify, request, send_file, send_from_directory

from build_index import ensure_index
from common import APP_DIR, DEPLOYED
from engine import TutorSession
from progress import Progress
from slides import slide_path

STATIC_DIR = APP_DIR / "static"

if not DEPLOYED:
    ensure_index()  # builds index/ on first run, or whenever a source file changed
    # Skipped when deployed: the bundle's index/ is pre-built and read-only, and a rebuild would
    # need Poppler/Tesseract, which don't exist on Vercel anyway.

app = Flask(__name__, static_folder=None)
progress = Progress()                    # quiz progress lives on disk, so a new chat keeps it
session = TutorSession(progress)         # a single desktop-app user; one session per process is enough


@app.get("/")
def index():
    return send_from_directory(STATIC_DIR, "index.html")


@app.get("/<path:filename>")
def static_files(filename):
    return send_from_directory(STATIC_DIR, filename)


@app.post("/api/send")
def send():
    data = request.get_json(force=True) or {}
    text = (data.get("message") or "").strip()
    if not text:
        return jsonify({"error": "empty message"}), 400
    try:
        return jsonify(session.send(text))
    except Exception as e:  # Ollama not running, a malformed model reply, ...
        return jsonify({"error": f"{type(e).__name__}: {e}"}), 502


@app.post("/api/quiz/answer")
def quiz_answer():
    data = request.get_json(force=True) or {}
    try:
        return jsonify(session.answer_quiz(data.get("id"), data.get("choice")))
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.post("/api/quiz/skip")
def quiz_skip():
    data = request.get_json(force=True) or {}
    try:
        return jsonify(session.skip_quiz(data.get("id")))
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.get("/api/progress")
def get_progress():
    return jsonify(progress.snapshot())


@app.get("/api/slide")
def slide():
    """The PDF page a citation points at, as a PNG; 404 when it has no page to show."""
    info = session.retriever.info(request.args.get("id", ""))
    path = slide_path(info)
    if path is None:
        return jsonify({"error": "no preview for this source"}), 404
    return send_file(path, mimetype="image/png", max_age=3600)


@app.post("/api/reset")
def reset():
    global session
    session = TutorSession(progress)  # a fresh conversation; quiz progress is kept
    return jsonify({"ok": True, "progress": progress.snapshot()})


if __name__ == "__main__":
    # for testing the API alone, in a browser tab, without the desktop window
    app.run(port=5151, debug=True)
