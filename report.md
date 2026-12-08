# COMP-4400 Tutor Chatbot: Project Report

## What we built

A local chatbot that tutors COMP-4400: Hoare logic, Prolog, Scheme and lambda
calculus, and the course's own RAG unit, running entirely on our own machines
through Ollama and qwen3:8b, no API and no network call. It is one coherent
program, not a set of separate toy demos. Every student message goes through
retrieval over the whole course, 1,968 chunks including 76 recovered from
scanned PDFs through Tesseract OCR, the model has six deterministic tools on
hand for anything it shouldn't guess at (weakest precondition, beta reduction,
a Prolog cut trace that can run the same query with the cut on or off and diff
the two result sets, mergesort, heap insert), and its final reply comes back
as a typed object (`reply`, `topic`, `ready_for_quiz`) that the program reads
directly, so whether a quiz question fires is a deterministic branch on a
schema field rather than a regex on the model's prose. Mastery per unit and a
streak persist in SQLite across restarts. On top of the chatbot, two further
scripts investigate its behaviour rather than chat with it: a parameter sweep
that measures correctness against token cost and latency, and a distillation
pipeline that teaches a 0.6B student to tutor the same way, using only the 8B
teacher's own filtered replies. The whole thing ships as a single
double-clickable `.exe`.

## Challenges and observations

**Retrieval finds the right neighbourhood, not always the single best section.** Asked
why a dictionary slows down as it fills, the embedding retriever ranked the resizing
note slightly ahead of the load-factor note (0.37 vs 0.33 cosine similarity); both are
genuinely relevant, but the one the question is most precisely about came second. This
matches what the lecture material documented about dense retrieval: it finds topic
similarity, not a guarantee of the single best match.

**The model cannot reliably trace multi-step heap arithmetic on its own, which is
exactly why the tool call exists.** The parameter sweep asked qwen3:8b to trace four
heap insertions by hand. At temperature 0 and 0.8 it got the sequence wrong both times;
at temperature 1.5 and with thinking enabled it got it right, but not consistently
across separate runs of the same deterministic setting, which is itself notable, since
greedy decoding is not perfectly reproducible even at temperature 0. The chatbot sidesteps
this entirely: when a student asks about an actual insertion, the model calls
`simulate_heap_insert` and reports an exact result instead of attempting the arithmetic
in free text. We watched it do exactly this and reproduce, unprompted, the same worked
example used in the course's own lecture material.

**Thinking buys correctness at a real, measurable cost.** We ran the same four
checkable questions (a heap trace, a parent-index check, a load-factor question and a
tail-call question) at temperature 0, 0.8, 1.5 and with thinking enabled. Only
thinking-on got every one right, 4/4, against 2 or 3 out of 4 for the rest, at about 51
seconds of total wall-clock time against roughly 15 to 16 seconds for the other
settings: about seven times the tokens and three times the wall-clock time of the
cheapest setting. That tradeoff is not abstract once you have the numbers in front of
you: a chatbot answering one-off facts can afford it, a chatbot serving many students
at once has to choose.

**The schema-controlled flow works, but its trigger is still a judgment call.** The
program's branch on `ready_for_quiz` is deterministic once the field arrives; what sets
that field is the model's own sense of whether the student understood, which fired
inconsistently across turns that looked, to a human reader, equally promising. The
structure guarantees how the program reacts, not when.

**Three bugs only showed up once the app was actually run, not in the scripted demo.**
Tesseract was silently wrong: OCR returned empty text with no error, because
git-bash's PATH resolved `tesseract` to a broken bundled copy with no language data,
shadowing the real install underneath it, and the only sign had been missing answers,
nothing in the code looked wrong. Fixed by checking an explicit `TESSERACT_CMD`
override and a known install path before ever falling back to PATH. Separately,
sqlite's own `with sqlite3.connect() as db` doesn't close the connection, it only
commits or rolls back, and Windows, unlike POSIX, then refuses to delete the file;
three failing tests found it before any user would have, fixed with our own context
manager that closes the handle in a `finally` block. And a one-word acknowledgment
("that makes sense") still needs a topic: the schema call forced a topic tag onto a
message that carried none at all, here landing on `sorting` out of nowhere, which
fired an unrelated quiz question, fixed with a similarity threshold in code that
forces `topic = "other"` before the quiz branch ever runs. None of the three fixes
touch the model at all, which is the same lesson as the heap tool: when the model's
judgment is unreliable on a particular shape of input, the fix belongs in the
surrounding code, not the prompt.

**Distillation transferred the tutoring behaviour, not just memorized answers, to a
held-out topic.** We generated 37 synthetic student messages across five topics,
withheld every message about recursion from training, had the teacher answer the
remaining 29 (28 kept after a rule-based filter: ends in a question, reasonable
length), and LoRA fine-tuned Qwen3-0.6B on those 24 training examples for three epochs,
about 41 seconds on the available GPU. Before fine-tuning, the base 0.6B model answered
every one of the 8 held-out recursion questions with a full markdown-formatted essay,
never once in the tutor's shape. After fine-tuning, all 8 replies kept the tutor's
rules (a short hint followed by one question), on a topic the student never saw a
single training example of. That is the cleanest result in the whole project: a few
dozen filtered examples were enough to transfer the format and posture of tutoring,
separately from any topic-specific knowledge.

## Status

The project runs end to end: `chatbot.py` for the live demo, `params_experiment.py`
and `distill/` for the investigative pieces, with every run's transcript saved under
`transcripts/`. The repository is up on GitHub and the presentation has been given;
this report is the last piece.
