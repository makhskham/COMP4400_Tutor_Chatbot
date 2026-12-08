"""Step 1: have the teacher write realistic student messages, covering every topic and kind,
with one topic held out entirely so step 4 can test whether the student generalizes."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import KINDS, TEST_TOPICS, TOPICS, ask, repeats, words

N = 4  # messages per topic and kind

SCHEMA = {"type": "object", "properties": {"messages": {"type": "array", "items": {"type": "string"}}},
          "required": ["messages"]}

WRITER = ("You write realistic messages that students in an introductory data structures and "
          "algorithms course send to the course's tutor chatbot: informal, first person, varied "
          "in wording and length. Never answer them.")

rows, kept_words = [], []
for topic in TOPICS:
    for kind, what in KINDS.items():
        text = ask([{"role": "system", "content": WRITER},
                    {"role": "user", "content": f"Topic: {topic}. Write {N} different messages from "
                                                 f"a student who {what}."}],
                   schema=SCHEMA)
        try:
            messages = json.loads(text)["messages"][:N]
        except (json.JSONDecodeError, KeyError, TypeError):
            print(f"{topic} / {kind}: reply was not the expected JSON, skipped")
            continue
        for m in messages:
            w = words(m)
            if not w or repeats(w, kept_words):
                continue
            kept_words.append(w)
            rows.append({"topic": topic, "kind": kind, "question": m.strip(), "test": topic in TEST_TOPICS})
        print(f"{topic} / {kind}: {len(messages)} written, {len(rows)} kept so far", flush=True)

out_dir = Path(__file__).parent / "data"
out_dir.mkdir(exist_ok=True)
with open(out_dir / "questions.jsonl", "w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r) + "\n")

print(f"\n{len(rows)} messages written to {out_dir / 'questions.jsonl'}, "
      f"{sum(r['test'] for r in rows)} of them on the held-out test topic ({TEST_TOPICS[0]})")
