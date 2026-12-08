"""Checks for the exact tools, the quiz bank and the progress store. These need no Ollama and
no course index:

    python -m unittest discover -s tests
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import quiz
from progress import Progress
from tools import beta_reduce, model_view, run_tool, simulate_heap_insert, trace_mergesort, trace_prolog, weakest_precondition


class HeapAndSort(unittest.TestCase):
    def test_heap_insert_sifts_up(self):
        self.assertEqual(simulate_heap_insert([2, 5, 4, 15, 9, 6], 3), {"result": [2, 5, 3, 15, 9, 6, 4], "path": [7, 3]})

    def test_mergesort(self):
        self.assertEqual(trace_mergesort([8, 3, 5, 1, 9, 2])["result"], [1, 2, 3, 5, 8, 9])


class WeakestPrecondition(unittest.TestCase):
    def test_two_assignments(self):
        r = weakest_precondition(["x := x + 1", "y := x * 2"], "y > 4")
        self.assertEqual(r["pre"], "(x + 1) * 2 > 4")
        self.assertEqual(len(r["steps"]), 3)
        self.assertEqual(r["steps"][1]["idx"], 1)  # statements are handled last to first

    def test_variable_not_in_formula_is_left_alone(self):
        r = weakest_precondition(["z := 5"], "x = 1")
        self.assertEqual(r["pre"], "x = 1")
        self.assertEqual(r["steps"][1]["count"], 0)

    def test_bad_statement_is_reported_not_raised(self):
        self.assertIn("error", run_tool("weakest_precondition", {"statements": ["x + 1"], "post": "x = 1"}))


class BetaReduction(unittest.TestCase):
    def test_simple(self):
        r = beta_reduce("(λx. x x) y")
        self.assertEqual((r["final"], r["count"], r["normal"]), ("y y", 1, True))

    def test_backslash_works_as_lambda(self):
        self.assertEqual(beta_reduce(r"(\x. \y. x) a b")["final"], "a")

    def test_capture_is_avoided(self):
        r = beta_reduce("(λx. λy. x y) y")
        self.assertEqual(r["final"], "λy'. y y'")
        self.assertIn("y to y'", r["steps"][0]["renamed"])

    def test_church_macros(self):
        r = beta_reduce("AND TRUE FALSE")
        self.assertEqual(r["final"], "λt. λf. f")
        self.assertTrue(r["macros"])

    def test_omega_does_not_terminate(self):
        r = beta_reduce("(λx. x x)(λx. x x)")
        self.assertFalse(r["normal"])
        self.assertEqual(r["count"], 30)

    def test_syntax_error_is_reported_not_raised(self):
        self.assertIn("error", run_tool("beta_reduce", {"term": "(λx. x"}))


class PrologTrace(unittest.TestCase):
    def test_cut_prunes_the_second_answer(self):
        r = trace_prolog("max(3, 1, M)")
        self.assertEqual(r["with_cut"]["sols"], ["M = 3"])
        self.assertEqual(r["without_cut"]["sols"], ["M = 3", "M = 1"])  # the red cut: removing it adds a wrong answer

    def test_classify(self):
        self.assertEqual(trace_prolog("classify(-2, C)")["with_cut"]["sols"], ["C = neg"])

    def test_custom_program(self):
        r = trace_prolog("likes(X, pizza)", ["likes(sam, pizza).", "likes(kim, pizza)."])
        self.assertEqual(r["with_cut"]["sols"], ["X = sam", "X = kim"])

    def test_unknown_query_without_program_is_an_error(self):
        self.assertIn("error", run_tool("trace_prolog", {"query": "foo(1)"}))

    def test_model_sees_a_summary_not_the_trace(self):
        seen = model_view("trace_prolog", trace_prolog("max(3, 1, M)"))
        self.assertEqual(set(seen), {"answers_with_cut", "answers_without_cut"})


class QuizAndProgress(unittest.TestCase):
    def test_every_question_is_well_formed(self):
        for unit, items in quiz.QUIZ_BANK.items():
            for q in items:
                self.assertEqual(len(q["choices"]), 4, q["id"])
                self.assertTrue(0 <= q["ans"] < 4, q["id"])
                self.assertEqual(quiz.find(q["id"])["unit"], unit)

    def test_public_question_does_not_leak_the_answer(self):
        shown = quiz.public(quiz.find("prolog:1"))
        self.assertNotIn("ans", shown)
        self.assertNotIn("why", shown)

    def test_progress_and_streak(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Progress(Path(tmp) / "p.sqlite")
            self.assertFalse(p.snapshot()["show"])
            self.assertEqual(p.record("prolog:0", "prolog", True), 1)
            self.assertEqual(p.record("prolog:1", "prolog", True), 2)
            self.assertEqual(p.record("scheme:0", "scheme", False), 0)  # a wrong answer resets the streak
            snap = p.snapshot()
            prolog = next(u for u in snap["units"] if u["id"] == "prolog")
            self.assertEqual((prolog["correct"], prolog["total"], prolog["pct"]), (2, 2, 100))
            p.record("prolog:1", "prolog", False)  # the latest attempt decides the ring
            self.assertEqual(next(u for u in p.snapshot()["units"] if u["id"] == "prolog")["correct"], 1)
            p.reset()
            self.assertFalse(p.snapshot()["show"])


if __name__ == "__main__":
    unittest.main()
