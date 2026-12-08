"""Vercel's Python runtime imports this file and serves whatever WSGI app is named `app`. The
project's actual Flask app lives in server.py at the repo root, one directory up from here."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from server import app  # noqa: E402
