"""Shared config for the distillation pipeline: qwen3:8b (teacher, via Ollama) teaches
Qwen3-0.6B (student, via transformers+LoRA) to tutor like the main chatbot."""
import json
import os
import re
import urllib.request

# Newer transformers tries to auto-download community "hub kernels" (e.g. liger-kernels)
# for speed; on Windows those pull in triton, which isn't reliably installable. Turn the
# feature off before transformers is imported anywhere downstream.
os.environ.setdefault("USE_HUB_KERNELS", "NO")

TEACHER = "qwen3:8b"
STUDENT = "Qwen/Qwen3-0.6B"
URL = "http://localhost:11434/api/chat"

TOPICS = [
    "hash table load factor and resizing",
    "collision handling with chaining or open addressing",
    "binary min-heap insertion and removal",
    "binary search tree traversals and two-child deletion",
    "recursion base cases and tail calls",
]
TEST_TOPICS = TOPICS[-1:]  # held out entirely: never trained on, used only to test generalization

KINDS = {
    "concept": "asks to understand how the idea works, in their own words",
    "fact": "asks a short factual question, like a formula or a running time",
}

TUTOR = (
    "You are a patient tutor for an introductory data structures and algorithms course. "
    "Give one short hint, then ask one question that moves the student toward the answer "
    "themselves. Never give the full answer outright. Keep every reply under 60 words."
)


def ask(messages, schema=None, seed=0, think=False):
    body = {"model": TEACHER, "messages": messages, "stream": False, "think": think, "options": {"seed": seed}}
    if schema:
        body["format"] = schema
    request = urllib.request.Request(URL, data=json.dumps(body).encode())
    with urllib.request.urlopen(request, timeout=180) as response:
        return json.loads(response.read())["message"]["content"]


def words(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def repeats(w, kept, limit=0.6):
    """True if these words overlap an already-kept message's by more than limit (Jaccard)."""
    return any(len(w & k) / len(w | k) > limit for k in kept)


def why(reply):
    """None if a reply is worth learning from, otherwise the first rule it breaks."""
    if not 6 <= len(reply.split()) <= 70:
        return "too short or too long"
    if not reply.strip().endswith("?"):
        return "does not end with a question"
    return None
