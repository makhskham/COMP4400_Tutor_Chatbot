"""The COMP-4400 tutor's engine: multi-turn conversation, RAG over the course, exact tool calls
(heap arithmetic, mergesort, weakest preconditions, beta reduction, Prolog traces), a
schema-constrained final reply the program branches on, and multiple-choice quick checks with
persistent progress. Used by both the terminal chatbot and the GUI, so neither can drift from
the other's behaviour.
"""
import json
import random
import re
import urllib.request
from typing import Literal, Optional

from pydantic import BaseModel

import quiz as quizlib
from common import CHAT_URL, DEPLOYED, GROQ_API_KEY, GROQ_MODEL, MODEL, TUTOR_POLICY
from progress import Progress
from quiz import QUIZ_BANK, UNIT_NAMES, UNIT_ORDER
from rag import Retriever
from tools import TOOLS, model_view, run_tool

TOPICS = Literal["hoare_logic", "prolog", "scheme", "lambda_calculus", "llm_rag", "other"]

# The "Show a worked example" chip, for the topics that have a real tool behind them.
EXAMPLES = {
    "hoare_logic": "Weakest precondition of x := x + 1; y := x * 2 for y > 4",
    "prolog": "Trace max(3, 1, M) in Prolog",
    "lambda_calculus": "Reduce AND TRUE FALSE",
}

# Chip text -> intent. The chips send these exact phrases; typing them works too.
INTENTS = [
    ("hint", re.compile(r"^(?:give me a )?hint\b", re.I)),
    ("simpler", re.compile(r"\bsimpler\b|\beli5\b", re.I)),
    ("example", re.compile(r"^show (?:me )?a worked example", re.I)),
    ("quiz", re.compile(r"^(?:quiz me|another question|test me)\b", re.I)),
]

# What the model is asked instead of the chip's own wording.
DIRECTIVES = {
    "hint": "I'm stuck on {topic}. Give me one hint that nudges me forward without giving away the answer.",
    "simpler": "Explain the last idea about {topic} again in simpler terms, with one everyday analogy.",
    "example": "Show me a short worked example for {topic}.",
}

CITE_RE = re.compile(r"\[([^\[\]]+?#[^\[\]\s]+)\]")


class TutorTurn(BaseModel):
    reply: str
    topic: TOPICS
    ready_for_quiz: bool


def _low_content(student, found, min_words=7, min_score=0.25):
    """True for a short acknowledgment ('ok', 'that makes sense', 'thanks') that carries no
    topic of its own: short message, and even the best-matching note barely resembles it.
    Classifying a topic (and so possibly firing a quiz) off a message like this is exactly
    what misfired in testing, so it is caught here in code rather than left to the model."""
    best_score = max((score for _, _, score in found), default=0.0)
    return len(student.split()) <= min_words and best_score < min_score


def ask(messages, tools=None, schema=None, think=False, options=None):
    if DEPLOYED:
        return _ask_groq(messages, tools, schema)
    body = {"model": MODEL, "messages": messages, "stream": False, "think": think}
    if tools:
        body["tools"] = tools
    if schema:
        body["format"] = schema
    if options:
        body["options"] = options
    request = urllib.request.Request(CHAT_URL, data=json.dumps(body).encode())
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.loads(response.read())


def _ask_groq(messages, tools, schema):
    """Groq's API is OpenAI-compatible chat completions, not Ollama's native shape: the reply
    lives under choices[0].message instead of message, and a tool call's arguments come back as
    a JSON string rather than an already-parsed object. Both are normalized here so the rest of
    the engine (written against Ollama's shape) doesn't need to know which backend answered."""
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is not set; the deployed demo has no chat backend configured")
    body = {"model": GROQ_MODEL, "messages": messages, "stream": False}
    if tools:
        body["tools"] = tools
    if schema:
        body["response_format"] = {"type": "json_object"}
    request = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json",
            # Cloudflare's WAF 403s the default "Python-urllib/..." user agent outright.
            "User-Agent": "COMP4400-Tutor-Chatbot/1.0",
        },
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        data = json.loads(response.read())
    message = data["choices"][0]["message"]
    for call in message.get("tool_calls") or []:
        call["function"]["arguments"] = json.loads(call["function"]["arguments"])
    return {"message": message}


def draft_reply(messages, log, tool_log):
    """Free-form generation, with the tools available. Returns the raw text of the final reply;
    tool calls along the way are run, logged, and recorded in tool_log with their full results
    (so the caller can pull out structured traces for the UI to visualize). The model itself is
    only shown a boiled-down version of the long traces."""
    working = list(messages)
    msg = {}
    for _ in range(3):
        data = ask(working, tools=TOOLS)
        msg = data["message"]
        tool_calls = msg.get("tool_calls")
        if not tool_calls:
            return msg.get("content", "")
        working.append(msg)
        for call in tool_calls:
            name = call["function"]["name"]
            args = call["function"]["arguments"]
            result = run_tool(name, args)
            seen = model_view(name, result)
            log(f"[tool call] {name}({args}) -> {seen}")
            tool_log.append({"name": name, "args": args, "result": result})
            working.append({"role": "tool", "tool_name": name, "content": json.dumps(seen)})
    return msg.get("content", "")


def structure_reply(student_message, raw_reply):
    """A second, schema-constrained call that turns the free-form draft into a typed object
    the program can branch on, without the program ever parsing the tutor's prose."""
    prompt = (
        f"STUDENT MESSAGE:\n{student_message}\n\nDRAFT TUTOR REPLY:\n{raw_reply}\n\n"
        "Return this turn in the required JSON shape: keep `reply` equal to the draft reply "
        "above, word for word; set `topic` to whichever of hoare_logic, prolog, scheme, "
        "lambda_calculus, llm_rag, other the turn was mainly about; set `ready_for_quiz` to "
        "true only if the student's own message shows they understood the concept just discussed."
    )
    data = ask([{"role": "user", "content": prompt}], schema=TutorTurn.model_json_schema())
    return TutorTurn.model_validate_json(data["message"]["content"])


def visual_from_tools(tool_log):
    """The first tool call this turn that has something to show, as (visual, code, hoare).
    'visual' is a stepper description for the chat window; 'code' is a highlighted program;
    'hoare' is a Pre / Statement / Post card."""
    for call in tool_log:
        name, result, args = call["name"], call["result"], call["args"]
        if "error" in result:
            continue
        if name == "trace_mergesort":
            return {"kind": "mergesort", **result}, None, None
        if name == "weakest_precondition":
            visual = {"kind": "wp", "title": "Weakest precondition", "stmts": result["statements"],
                      "post": result["post"], "steps": result["steps"], "result": result["pre"]}
            hoare = {"pre": result["pre"], "stmt": "; ".join(result["statements"]), "post": result["post"]}
            return visual, None, hoare
        if name == "beta_reduce":
            visual = {"kind": "beta", "title": f"β-reduction of {result['term']}", "steps": result["steps"],
                      "normal": result["normal"], "final": result["final"], "count": result["count"],
                      "macros": result["macros"]}
            return visual, None, None
        if name == "trace_prolog":
            visual = {"kind": "prolog", "title": f"Prolog trace: {result['query']}", "query": result["query"],
                      "variants": {"on": result["with_cut"], "off": result["without_cut"]}}
            code = {"lang": "Prolog", "caption": result["title"], "src": "\n".join(result["clauses"])}
            return visual, code, None
    return None, None, None


class TutorSession:
    """One conversation: history, the retriever, and which quiz questions have already
    been asked. Call .send(text) once per student message."""

    def __init__(self, progress=None):
        self.retriever = Retriever()
        self.progress = progress or Progress()
        self.messages = [{"role": "system", "content": TUTOR_POLICY}]
        self.asked_quizzes = {topic: set() for topic in QUIZ_BANK}
        self.last_topic = "other"   # the last real topic, which the hint / simpler / example chips act on
        self.last_query = ""        # the last real question, so those chips retrieve the same notes

    # ------------------------------------------------------------------ quick checks
    def _pick_quiz(self, topic):
        remaining = [q for q in QUIZ_BANK.get(topic, []) if q["id"] not in self.asked_quizzes[topic]]
        if not remaining:
            return None
        q = random.choice(remaining)
        self.asked_quizzes[topic].add(q["id"])
        return q

    def _quiz_turn(self, log):
        """'Quiz me' / 'Another question': a question from the current unit, or the next unit that
        still has one. No model call is needed, so it is instant."""
        last = self.last_topic
        order = [last] + [u for u in UNIT_ORDER if u != last] if last != "other" else list(UNIT_ORDER)
        for i, unit in enumerate(order):
            q = self._pick_quiz(unit)
            if not q:
                continue
            if last == "other":
                reply = f"Let's start with {UNIT_NAMES[unit]}."
            elif i == 0:
                reply = "Let's check what stuck."
            else:
                reply = (f"You've seen every question I have on {UNIT_NAMES[last]} this session, "
                         f"so here is one from {UNIT_NAMES[unit]}.")
            log(f"[quiz] unit={unit}, {len(QUIZ_BANK[unit])} questions in the bank")
            self.last_topic = unit
            return reply, unit, quizlib.public(q)
        return ("You've been through every question I have this session. Ask me about any unit "
                "and we can dig back in."), self.last_topic, None

    def answer_quiz(self, quiz_id, choice):
        """Grade one answer, record it, and return the explanation plus the best-matching course
        chunk as a real citation."""
        q = quizlib.find(quiz_id)
        if q is None or not isinstance(choice, int) or not 0 <= choice < len(q["choices"]):
            raise ValueError("unknown question or choice")
        correct = choice == q["ans"]
        streak = self.progress.record(q["id"], q["unit"], correct)
        self.last_topic = q["unit"]
        return {
            "correct": correct, "answer": q["ans"], "why": q["why"], "streak": streak,
            "streak_hit": correct and streak % 3 == 0,
            "source": self._source_for(q), "progress": self.progress.snapshot(),
        }

    def skip_quiz(self, quiz_id):
        q = quizlib.find(quiz_id)
        if q is None:
            raise ValueError("unknown question")
        self.last_topic = q["unit"]
        return {"answer": q["ans"], "why": q["why"], "source": self._source_for(q)}

    def _source_for(self, q):
        """The course chunk that best matches a question and its correct answer."""
        try:
            top = self.retriever.search(f"{q['q']} {q['choices'][q['ans']]}", k=1)
        except Exception:
            return None  # Ollama's embedding model is unreachable; the explanation still stands
        return self.retriever.info(top[0][0], top[0][2]) if top else None

    # ------------------------------------------------------------------ one turn
    def _intent(self, student):
        for name, pattern in INTENTS:
            if pattern.search(student.strip()):
                return name
        return None

    def send(self, student: str) -> dict:
        """Returns {"reply", "topic", "last_topic", "quiz", "log", "visual", "code", "hoare",
        "sources", "progress"}. "visual", "code" and "hoare" are None unless a tool that
        produces a worked example was called this turn; "quiz" is None unless a quick check
        fires; "sources" maps every cited or retrieved chunk id to what a citation card shows."""
        log_lines = []
        log = log_lines.append
        intent = self._intent(student)

        if intent == "quiz":
            reply, topic, quiz = self._quiz_turn(log)
            self.messages.append({"role": "user", "content": student})
            self.messages.append({"role": "assistant", "content": reply})
            return self._payload(reply, topic, quiz, log_lines, None, None, None, {})

        question = student
        directive = False  # True when the chip is rewritten into a request about the current topic
        if intent == "example" and self.last_topic in EXAMPLES:
            question = EXAMPLES[self.last_topic]
        elif intent in DIRECTIVES:
            if self.last_topic == "other":
                what = {"hint": "give you a useful hint", "simpler": "put it in simpler terms",
                        "example": "walk through an example"}[intent]
                reply = ("Tell me which unit you are on first: Hoare logic, Prolog, Scheme, lambda "
                         f"calculus, or the LLM unit. Then I can {what}.")
                self.messages.append({"role": "user", "content": student})
                self.messages.append({"role": "assistant", "content": reply})
                return self._payload(reply, "other", None, log_lines, None, None, None, {})
            question = DIRECTIVES[intent].format(topic=UNIT_NAMES[self.last_topic])
            directive = True

        # Chips like "Give me a hint" say nothing about the topic, so retrieval uses the last real question.
        search_text = self.last_query if directive and self.last_query else question
        found = self.retriever.search(search_text, k=3)
        log(f"[retrieved] {', '.join(f'{cid} ({score:.2f})' for cid, _, score in found)}")
        notes_block = "\n\n".join(f"[{cid}] {text}" for cid, text, _ in found)
        checkpoint = len(self.messages)
        self.messages.append({"role": "user", "content": f"COURSE NOTES:\n\n{notes_block}\n\nSTUDENT: {question}"})

        tool_log = []
        try:
            raw = draft_reply(self.messages, log, tool_log)
            turn = structure_reply(question, raw)
        except Exception:
            del self.messages[checkpoint:]  # leave the history as it was, so the student can just retry
            raise
        if _low_content(question, found):
            log("[override] low-content turn: forcing topic='other', ready_for_quiz=False")
            turn = turn.model_copy(update={"topic": "other", "ready_for_quiz": False})
        self.messages.append({"role": "assistant", "content": turn.reply})

        if turn.topic != "other":
            self.last_topic = turn.topic
        if not intent:
            self.last_query = question

        quiz = None
        if turn.ready_for_quiz and turn.topic in QUIZ_BANK:
            q = self._pick_quiz(turn.topic)
            if q:
                quiz = quizlib.public(q)
            else:
                log(f"[skipped quiz] every {turn.topic} question already asked this session")

        visual, code, hoare = visual_from_tools(tool_log)
        sources = self._sources(turn.reply, found)
        return self._payload(turn.reply, turn.topic, quiz, log_lines, visual, code, hoare, sources)

    def _sources(self, reply, found):
        """Everything the reply cites, plus everything that was retrieved, as chip/preview data."""
        scores = {cid: score for cid, _, score in found}
        ids = list(dict.fromkeys(CITE_RE.findall(reply) + list(scores)))
        out = {}
        for cid in ids:
            info = self.retriever.info(cid, scores.get(cid))
            if info:
                out[cid] = info
        return out

    def _payload(self, reply, topic, quiz, log_lines, visual, code, hoare, sources):
        return {
            "reply": reply, "topic": topic, "last_topic": self.last_topic, "quiz": quiz,
            "log": log_lines, "visual": visual, "code": code, "hoare": hoare,
            "sources": sources, "progress": self.progress.snapshot(),
        }
