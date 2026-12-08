"""Run the same checkable DS&A questions at several sampling settings, and compare
correctness against latency and token cost. Writes transcripts/params_experiment.md.
"""
import json
import re
import time
import urllib.request

from common import CHAT_URL, MODEL
from tools import simulate_heap_insert

SYSTEM = "Answer the question. End your reply with exactly one line of the form 'Answer: <answer>'."

ANSWER = re.compile(r"answer\s*:\s*(.*)", re.I)


def heap_sequence(keys):
    heap = []
    for k in keys:
        heap = simulate_heap_insert(heap, k)["result"]
    return heap


QUESTIONS = [
    {
        "name": "heap-sequence",
        "text": "Insert the keys 42, 17, 8, 35 in this order into an empty 1-based min-heap "
                "stored in an array. What is the final array? Answer with the array as a list, "
                "for example [1, 2, 3].",
        "expected": lambda: heap_sequence([42, 17, 8, 35]),
        "parse": lambda text: json.loads(text) if text.strip().startswith("[") else None,
    },
    {
        "name": "parent-chain",
        "text": "In a 1-based heap, what is the parent of the parent of a[29]? Answer with a "
                "single integer.",
        "expected": lambda: 29 // 2 // 2,
        "parse": lambda text: int(re.search(r"-?\d+", text).group()) if re.search(r"-?\d+", text) else None,
    },
    {
        "name": "load-factor",
        "text": "A hash table has 180 keys stored in 256 slots. What is its load factor, "
                "rounded to two decimal places? Answer with just the number.",
        "expected": lambda: round(180 / 256, 2),
        "parse": lambda text: float(re.search(r"-?\d+\.?\d*", text).group()) if re.search(r"-?\d+\.?\d*", text) else None,
    },
    {
        "name": "tail-call",
        "text": "In the function body `return f(n - 1) + 1;`, is the call to f a tail call? "
                "Answer with yes or no only.",
        "expected": lambda: "no",
        "parse": lambda text: "yes" if "yes" in text.lower() else ("no" if "no" in text.lower() else None),
    },
]

SETTINGS = [
    {"label": "temperature 0.0, thinking off", "think": False, "options": {"temperature": 0.0}},
    {"label": "temperature 0.8, thinking off", "think": False, "options": {"temperature": 0.8}},
    {"label": "temperature 1.5, thinking off", "think": False, "options": {"temperature": 1.5}},
    {"label": "default temperature, thinking on", "think": True, "options": {}},
]


def ask(question_text, think, options):
    body = {"model": MODEL, "stream": False, "think": think, "options": options,
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question_text}]}
    request = urllib.request.Request(CHAT_URL, data=json.dumps(body).encode())
    t0 = time.time()
    with urllib.request.urlopen(request, timeout=180) as response:
        data = json.loads(response.read())
    data["_wall_seconds"] = time.time() - t0
    return data


def final_answer(text):
    lines = [line for line in text.splitlines() if line.strip()]
    for line in reversed(lines):
        m = ANSWER.search(line)
        if m:
            return m.group(1).strip()
    return text.strip()


def run():
    rows = []
    for q in QUESTIONS:
        expected = q["expected"]()
        for setting in SETTINGS:
            data = ask(q["text"], setting["think"], setting["options"])
            content = data["message"].get("content", "")
            answer_text = final_answer(content)
            try:
                given = q["parse"](answer_text)
            except Exception:
                given = None
            correct = given == expected
            row = {
                "question": q["name"],
                "setting": setting["label"],
                "correct": correct,
                "given": given,
                "expected": expected,
                "eval_count": data.get("eval_count", 0),
                "eval_seconds": data.get("eval_duration", 0) / 1e9,
                "wall_seconds": data["_wall_seconds"],
            }
            rows.append(row)
            print(f"[{q['name']:<13}] {setting['label']:<28} "
                  f"{'OK  ' if correct else 'WRONG'} given={given!r:<20} expected={expected!r:<20} "
                  f"tokens={row['eval_count']:>4} wall={row['wall_seconds']:.1f}s")
    return rows


def write_report(rows, path):
    lines = ["# Parameter / performance comparison\n",
             "| question | setting | correct | given | expected | tokens | wall seconds |",
             "|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['question']} | {r['setting']} | {'yes' if r['correct'] else 'no'} "
                      f"| {r['given']} | {r['expected']} | {r['eval_count']} | {r['wall_seconds']:.2f} |")
    by_setting = {}
    for r in rows:
        s = by_setting.setdefault(r["setting"], {"correct": 0, "n": 0, "tokens": 0, "seconds": 0.0})
        s["correct"] += r["correct"]
        s["n"] += 1
        s["tokens"] += r["eval_count"]
        s["seconds"] += r["wall_seconds"]
    lines.append("\n## Totals per setting\n")
    lines.append("| setting | correct | total tokens | total wall seconds |")
    lines.append("|---|---|---|---|")
    for setting, s in by_setting.items():
        lines.append(f"| {setting} | {s['correct']}/{s['n']} | {s['tokens']} | {s['seconds']:.2f} |")
    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    from pathlib import Path
    results = run()
    out = Path(__file__).parent / "transcripts" / "params_experiment.md"
    write_report(results, out)
    print(f"\nwrote {out}")
