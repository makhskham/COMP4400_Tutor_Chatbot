"""Quiz progress that survives restarts: which questions the student has answered correctly,
and their current streak. Stored in a small SQLite file under data/. A new conversation
does not clear it; run `python progress.py --reset` to start over.
"""
import contextlib
import sqlite3
import sys
import threading
from pathlib import Path

from common import APP_DIR, DEPLOYED
from quiz import QUIZ_BANK, UNIT_NAMES, UNIT_ORDER, UNIT_SHORT

# The deployed bundle's own folder is read-only; /tmp is the only writable path, and it's wiped
# whenever a serverless instance recycles, so progress on the deployed demo doesn't persist
# across cold starts the way it does on a normal run.
DB_PATH = Path("/tmp/progress.sqlite") if DEPLOYED else APP_DIR / "data" / "progress.sqlite"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS answers (
    question_id TEXT PRIMARY KEY,
    unit        TEXT NOT NULL,
    correct     INTEGER NOT NULL,   -- result of the most recent attempt
    attempts    INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value INTEGER NOT NULL);
"""


class Progress:
    def __init__(self, path=DB_PATH):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        with self._db() as db:
            db.executescript(_SCHEMA)

    def _connect(self):
        return sqlite3.connect(self.path)

    @contextlib.contextmanager
    def _db(self):
        """A connection that commits (or rolls back) like sqlite3's own context manager, and is
        also closed afterward -- sqlite3.Connection.__exit__ only ends the transaction, so a bare
        `with self._connect() as db` leaks an open handle, which Windows then refuses to delete."""
        db = self._connect()
        try:
            with db:
                yield db
        finally:
            db.close()

    def record(self, question_id, unit, correct):
        """Store one answer and update the streak. Returns the new streak."""
        with self._lock, self._db() as db:
            db.execute(
                "INSERT INTO answers (question_id, unit, correct, attempts) VALUES (?, ?, ?, 1) "
                "ON CONFLICT(question_id) DO UPDATE SET correct = excluded.correct, "
                "attempts = attempts + 1",
                (question_id, unit, int(correct)),
            )
            row = db.execute("SELECT value FROM meta WHERE key = 'streak'").fetchone()
            streak = (row[0] if row else 0) + 1 if correct else 0
            db.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('streak', ?)", (streak,))
            return streak

    def snapshot(self):
        """Everything the progress strip draws: one ring per unit plus the streak."""
        with self._lock, self._db() as db:
            rows = db.execute("SELECT unit, SUM(correct), COUNT(*) FROM answers GROUP BY unit").fetchall()
            streak_row = db.execute("SELECT value FROM meta WHERE key = 'streak'").fetchone()
        right = {unit: (int(c or 0), int(n)) for unit, c, n in rows}
        units = []
        for unit in UNIT_ORDER:
            total = len(QUIZ_BANK[unit])
            correct = right.get(unit, (0, 0))[0]
            units.append({
                "id": unit,
                "name": UNIT_SHORT[unit],
                "correct": correct,
                "total": total,
                "pct": round(100 * correct / total) if total else 0,
                "score": f"{correct}/{total}",
                "title": f"{UNIT_NAMES[unit]}: {correct} of {total} questions correct",
            })
        return {
            "show": bool(rows),
            "streak": streak_row[0] if streak_row else 0,
            "units": units,
        }

    def reset(self):
        with self._lock, self._db() as db:
            db.execute("DELETE FROM answers")
            db.execute("DELETE FROM meta")


if __name__ == "__main__":
    if "--reset" in sys.argv:
        Progress().reset()
        print("quiz progress cleared")
    else:
        print(Progress().snapshot())
