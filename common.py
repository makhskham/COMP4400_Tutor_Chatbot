"""Shared configuration for the COMP-4400 chatbot project."""
import os
import sys
from pathlib import Path

# Where the project's on-disk data (static/, index/, data/) and the course folder actually live.
# A plain `python chatbot.py` run has this next to common.py, same as always. A frozen TutorChatbot.exe
# built with PyInstaller unpacks its code into a temp folder, so __file__ would point there instead;
# sys.executable is the real .exe's path, which is what has to sit beside static/, index/ and the
# course folder for any of this to still resolve correctly.
APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent

# Vercel sets this automatically at build and runtime. Ollama can't run on serverless, so the
# deployed demo swaps to a hosted chat model (Groq) and an embedding model bundled into the
# function itself (see rag.py), instead of calling localhost:11434 like a normal run does.
DEPLOYED = bool(os.environ.get("VERCEL"))

MODEL = "qwen3:8b"
EMBED_MODEL = "all-minilm"
CHAT_URL = "http://localhost:11434/api/chat"
EMBED_URL = "http://localhost:11434/api/embed"

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")

TUTOR_POLICY = (
    "You are a patient tutor for COMP-4400, Principles of Programming Languages: Hoare logic "
    "and axiomatic semantics, Prolog and the cut, Scheme, lambda calculus, and the LLM unit "
    "(Ollama, GBNF, how LLMs work, thinking models, RAG, fine-tuning and distillation). Guide "
    "the student toward the answer with one hint and one question at a time; never hand over a "
    "full worked solution unless the student has already tried and asked directly for it. When "
    "course notes are given to you, answer using them and cite the section id in square "
    "brackets, exactly as it was given to you (for example [7_AxiomaticSemantics#58]). If the "
    "notes do not cover something, say so plainly instead of guessing. If a heap computation is "
    "involved, call the heap tool instead of doing the arithmetic yourself. If the student asks "
    "to see an example, a trace, or how mergesort actually works on numbers, call "
    "trace_mergesort instead of describing it only in words. If the student asks for a weakest "
    "precondition, call weakest_precondition; if they ask you to reduce a lambda term, call "
    "beta_reduce; if they ask you to trace a Prolog query or show what the cut does, call "
    "trace_prolog. After any tool returns, briefly describe what it shows in one or two "
    "sentences, since the exact steps will be shown to the student separately. Put code in "
    "fenced blocks tagged prolog, scheme or lambda, and write a Hoare triple on one line as "
    "{P} C {Q}. Keep replies under 100 words."
)
