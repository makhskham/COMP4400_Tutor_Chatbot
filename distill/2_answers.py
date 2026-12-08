"""Step 2: the teacher answers every non-test message as the tutor; rules as code keep only
the replies worth learning from, then split them into a train/valid set."""
import json
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import TUTOR, ask, why

data_dir = Path(__file__).parent / "data"
rows = [r for r in map(json.loads, open(data_dir / "questions.jsonl", encoding="utf-8")) if not r["test"]]

kept, dropped, broken = [], 0, Counter()
for i, r in enumerate(rows, 1):
    for seed in (0, 1):  # a second sample if the first breaks a rule
        reply = ask([{"role": "system", "content": TUTOR}, {"role": "user", "content": r["question"]}], seed=seed)
        reason = why(reply)
        if reason is None:
            kept.append({"prompt": [{"role": "user", "content": r["question"]}],
                         "completion": [{"role": "assistant", "content": reply}]})
            break
        broken[reason] += 1
    else:
        dropped += 1
    print(f"{i}/{len(rows)} answered, {len(kept)} kept so far", flush=True)

random.Random(0).shuffle(kept)
n_valid = max(1, len(kept) // 6)
for name, part in (("valid", kept[:n_valid]), ("train", kept[n_valid:])):
    with open(data_dir / f"{name}.jsonl", "w", encoding="utf-8") as f:
        for example in part:
            f.write(json.dumps(example) + "\n")

print(f"\n{len(kept)} replies kept ({len(kept) - n_valid} train, {n_valid} valid), {dropped} messages dropped")
print("rules broken: " + (", ".join(f"{k} {v}" for k, v in broken.most_common()) or "none"))
