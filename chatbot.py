"""The COMP-4400 tutor chatbot.

    python chatbot.py          # opens the chat window (the default)
    python chatbot.py --cli    # the same tutor, in the terminal
    python chatbot.py --demo   # a scripted terminal conversation, for a reproducible transcript
"""
import sys

import quiz as quizlib
from common import MODEL
from engine import TutorSession


def print_visual(result):
    visual = result["visual"]
    if not visual:
        return
    kind = visual["kind"]
    if kind == "mergesort":
        for step in visual["steps"]:
            arrow = "split ->" if step["type"] == "split" else "merge  ->"
            src = step.get("array", f"{step['left']} + {step['right']}")
            dst = f"{step['left']} | {step['right']}" if step["type"] == "split" else step["result"]
            print(f"  {'  ' * step['depth']}{src} {arrow} {dst}")
        print(f"  sorted: {visual['result']}\n")
    elif kind == "wp":
        for step in visual["steps"][1:]:
            print(f"  {visual['stmts'][step['idx']]:<18} {step['before']}  ->  "
                  f"{''.join(p['t'] for p in step['parts'])}")
        print(f"  weakest precondition: {visual['result']}\n")
    elif kind == "beta":
        for step in visual["steps"]:
            before = "".join(p["t"] for p in step["before"])
            after = "".join(p["t"] for p in step["after"])
            print(f"  {before}  ->  {after}" if after else f"  {before}  (already in normal form)")
        print(f"  {'normal form' if visual['normal'] else 'stopped'}: {visual['final']}\n")
    elif kind == "prolog":
        for label, run in (("with the cut", visual["variants"]["on"]), ("without the cut", visual["variants"]["off"])):
            print(f"  {label}:")
            for e in run["events"]:
                print(f"    {'  ' * e['depth']}{e['kind']:<6} {e['text']}")
        print()


def ask_quiz(quiz, session, interactive):
    """Print a quick check; in interactive mode, take an answer and grade it."""
    print(f"[quick check, {quiz['unit']}] {quiz['question']}")
    for i, choice in enumerate(quiz["choices"]):
        print(f"   {'ABCD'[i]}. {choice}")
    if not interactive:
        print()
        return
    typed = input("answer (a-d, enter to skip)> ").strip().lower()
    if typed and typed[0] in "abcd":
        r = session.answer_quiz(quiz["id"], "abcd".index(typed[0]))
        print(("Correct. " if r["correct"] else f"Not quite, the answer is {'ABCD'[r['answer']]}. ") + r["why"])
        print(f"streak: {r['streak']}\n")
    else:
        r = session.skip_quiz(quiz["id"])
        print(f"Skipped. The answer is {'ABCD'[r['answer']]}. {r['why']}\n")


def run_cli(demo: bool):
    session = TutorSession()
    print(f"Tutor ({MODEL}) -- type 'quit' to exit\n")

    if demo:
        lines = iter([
            "what's the difference between a green cut and a red cut in prolog?",
            "ok that makes sense, is a red cut always a bad idea to use?",
            "what is the weakest precondition for x := x + 1; {x = 5}?",
            "weakest precondition of x := x + 1; y := x * 2 for y > 4",
            "reduce (λx. x x) y, one step at a time",
            "trace max(3, 1, M) in prolog, and show me what the cut does",
            "insert 3 into the min-heap [2, 5, 4, 15, 9, 6], what do I get?",
            "show me an example of mergesort on [8, 3, 5, 1, 9, 2]",
            "quiz me",
        ])
    else:
        lines = iter(lambda: input("student> ").strip(), "")

    for student in lines:
        if student.lower() in ("quit", "exit"):
            break
        if demo:
            print(f"student> {student}")
        result = session.send(student)
        for line in result["log"]:
            print(f"  {line}")
        print(f"tutor> {result['reply']}\n")
        print_visual(result)
        if result["code"]:
            print(f"  [{result['code']['lang']}: {result['code']['caption']}]")
            for line in result["code"]["src"].splitlines():
                print(f"    {line}")
            print()
        if result["quiz"]:
            ask_quiz(result["quiz"], session, interactive=not demo)


def run_gui():
    from gui import launch
    launch()


if __name__ == "__main__":
    if "--cli" in sys.argv or "--demo" in sys.argv:
        run_cli(demo="--demo" in sys.argv)
    else:
        run_gui()
