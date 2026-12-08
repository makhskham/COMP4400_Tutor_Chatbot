"""Step 4: the student before and after LoRA, on messages about the topic it never trained on."""
import os
os.environ.setdefault("USE_HUB_KERNELS", "NO")  # avoid the triton-dependent hub kernel path on Windows

import json
import sys
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

sys.path.insert(0, str(Path(__file__).parent))
from common import STUDENT, why

data_dir = Path(__file__).parent / "data"
out_dir = Path(__file__).parent / "out"

device = "cuda" if torch.cuda.is_available() else "cpu"
tok = AutoTokenizer.from_pretrained(STUDENT)
base = AutoModelForCausalLM.from_pretrained(STUDENT, torch_dtype=torch.float32)
model = PeftModel.from_pretrained(base, str(out_dir / "adapter")).to(device).eval()

tests = [r for r in map(json.loads, open(data_dir / "questions.jsonl", encoding="utf-8")) if r["test"]]


def reply(m, text):
    ids = tok.apply_chat_template([{"role": "user", "content": text}], add_generation_prompt=True,
                                   enable_thinking=False, return_tensors="pt", return_dict=True).to(device)
    out = m.generate(**ids, max_new_tokens=80, do_sample=False, pad_token_id=tok.eos_token_id)
    return tok.decode(out[0, ids["input_ids"].shape[1]:], skip_special_tokens=True).strip()


score = {"before": 0, "after": 0}
lines = []
for r in tests:
    with model.disable_adapter():
        before = reply(model, r["question"])
    after = reply(model, r["question"])
    wb, wa = why(before), why(after)
    score["before"] += wb is None
    score["after"] += wa is None
    block = (f"[{r['kind']}] {r['question']}\n"
             f" before ({wb or 'keeps the rules'}): {before}\n"
             f" after  ({wa or 'keeps the rules'}): {after}\n")
    print(block)
    lines.append(block)

summary = (f"replies that keep the tutor's rules, on {len(tests)} held-out messages about a topic "
           f"never trained on: before {score['before']}/{len(tests)}, after {score['after']}/{len(tests)}")
print(summary)

out_path = Path(__file__).parent.parent / "transcripts" / "distill_compare.txt"
out_path.write_text("\n".join(lines) + "\n" + summary + "\n", encoding="utf-8")
print(f"\nwrote {out_path}")
