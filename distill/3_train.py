"""Step 3: LoRA fine-tune the student (Qwen3-0.6B) on the teacher's kept replies."""
import os
os.environ.setdefault("USE_HUB_KERNELS", "NO")  # avoid the triton-dependent hub kernel path on Windows

import sys
from pathlib import Path

import torch
from datasets import load_dataset
from peft import LoraConfig
from trl import SFTConfig, SFTTrainer

sys.path.insert(0, str(Path(__file__).parent))
from common import STUDENT

data_dir = Path(__file__).parent / "data"
out_dir = Path(__file__).parent / "out"

gpu = torch.cuda.is_available()
print(f"CUDA available: {gpu}" + (f" ({torch.cuda.get_device_name(0)})" if gpu else " (training on CPU)"))

data = load_dataset("json", data_files={"train": str(data_dir / "train.jsonl"), "valid": str(data_dir / "valid.jsonl")})

trainer = SFTTrainer(
    model=STUDENT,
    train_dataset=data["train"],
    eval_dataset=data["valid"],
    peft_config=LoraConfig(r=16, lora_alpha=32, target_modules="all-linear", task_type="CAUSAL_LM"),
    args=SFTConfig(
        output_dir=str(out_dir / "run"), num_train_epochs=3,
        learning_rate=2e-4, per_device_train_batch_size=2, max_length=512, logging_steps=2,
        eval_strategy="epoch", eval_on_start=True, save_strategy="no", report_to="none",
        bf16=gpu, use_cpu=not gpu,
    ),
)

print(f"training on {trainer.args.device}: {len(data['train'])} examples, {len(data['valid'])} for validation")
trainer.train()
trainer.save_model(str(out_dir / "adapter"))
trainer.state.save_to_json(str(out_dir / "log.json"))
print(f"adapter saved to {out_dir / 'adapter'}, training log in {out_dir / 'log.json'}")
