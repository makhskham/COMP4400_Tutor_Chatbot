"""The server-side quiz chips go through TutorSession.send without a model call. These need no
Ollama and no course index:

    python -m unittest discover -s tests
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import engine
from progress import Progress


class QuizChipTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = mock.patch.object(engine, "Retriever", mock.Mock())
        patcher.start()
        self.addCleanup(patcher.stop)
        self.session = engine.TutorSession(Progress(Path(tmp.name) / "progress.sqlite"))

    def test_quiz_me_returns_a_card_with_no_answer_in_it(self):
        out = self.session.send("Quiz me")
        self.assertIsNotNone(out["quiz"])
        self.assertNotIn("answer", out["quiz"])
        self.assertNotIn("why", out["quiz"])
        self.assertTrue(any(line.startswith("[quiz]") for line in out["log"]))

    def test_another_question_never_repeats_within_a_session(self):
        seen = set()
        for _ in range(3):
            out = self.session.send("Another question")
            if out["quiz"] is None:
                break
            self.assertNotIn(out["quiz"]["id"], seen)
            seen.add(out["quiz"]["id"])
        self.assertGreaterEqual(len(seen), 3)


if __name__ == "__main__":
    unittest.main()
