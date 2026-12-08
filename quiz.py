"""The quick-check question bank. Each question is multiple choice, with a hint and a short
explanation shown after the student answers. The explanation deliberately cites no chunk id:
when a question is answered, the engine retrieves the best-matching course chunk and attaches
it as a real citation, so a citation can never point at a chunk that does not exist."""

UNIT_ORDER = ["hoare_logic", "prolog", "scheme", "lambda_calculus", "llm_rag"]
UNIT_NAMES = {
    "hoare_logic": "Hoare logic",
    "prolog": "Prolog",
    "scheme": "Scheme",
    "lambda_calculus": "Lambda calculus",
    "llm_rag": "LLM and RAG",
}
UNIT_SHORT = {
    "hoare_logic": "Hoare",
    "prolog": "Prolog",
    "scheme": "Scheme",
    "lambda_calculus": "λ-calc",
    "llm_rag": "LLM",
}

_RAW = {
    "hoare_logic": [
        {
            "q": "What are the three things a loop invariant must satisfy: start, maintain, and what else?",
            "choices": [
                "It is true only on the final iteration",
                "Together with the negated guard, it implies the postcondition",
                "It must be identical to the loop guard",
                "It must not mention the variables the loop changes",
            ],
            "ans": 1,
            "hint": "Think about what you know at the moment the guard turns false.",
            "why": "On exit you know the invariant and the negated guard. Those two together must be "
                   "enough to prove the postcondition.",
        },
        {
            "q": "Why is the Hoare triple {false} C {Q} always valid, for any C and Q?",
            "choices": [
                "No state satisfies false, so the triple promises nothing",
                "Because C never terminates",
                "Because Q is always true after C",
                "Because C is skipped when the precondition is false",
            ],
            "ans": 0,
            "hint": "A triple only makes a promise about states that satisfy its precondition.",
            "why": "A triple says: from any state satisfying P, running C ends in a state satisfying Q. "
                   "With P = false there are no such states, so there is nothing to violate.",
        },
    ],
    "prolog": [
        {
            "q": "What's the difference between a green cut and a red cut?",
            "choices": [
                "A green cut is faster and a red cut is slower",
                "A green cut only prunes wasted work, while a red cut changes which answers you get",
                "A green cut commits to the clause; a red cut does not",
                "Red cuts only work inside findall",
            ],
            "ans": 1,
            "hint": "Delete the cut in your head. Do the solutions change?",
            "why": "Removing a green cut never changes the set of answers. Removing a red cut does, "
                   "which is why clause order starts to matter.",
        },
        {
            "q": "Why can clause order change whether a Prolog query terminates?",
            "choices": [
                "Prolog sorts clauses alphabetically before trying them",
                "Clause order only affects how answers are printed",
                "Prolog tries clauses top to bottom, depth first, so a recursive clause tried first can loop forever",
                "Prolog always tries the last clause first",
            ],
            "ans": 2,
            "hint": "Prolog searches depth first, in the order the clauses are written.",
            "why": "Search is depth first and clauses are tried in file order. If a recursive clause "
                   "comes before the base case, the search can descend forever.",
        },
    ],
    "scheme": [
        {
            "q": "What makes a recursive call a tail call?",
            "choices": [
                "Nothing is left to do after the call returns",
                "The function calls itself",
                "The call is the last line in the file",
                "The function uses an accumulator argument",
            ],
            "ans": 0,
            "hint": "Look at what still has to happen once the recursive call comes back.",
            "why": "In a tail call the result of the call is the result of the function, so the frame "
                   "can be reused. An accumulator is one way to get there, not the definition.",
        },
        {
            "q": "In `let`, are the bindings' initial values evaluated in the outer scope or one after another?",
            "choices": [
                "One after another, each seeing the earlier ones",
                "Right to left, in the inner scope",
                "Lazily, only when first used",
                "All in the outer scope, before any binding exists",
            ],
            "ans": 3,
            "hint": "Compare let with let*. Which one lets a binding see the one before it?",
            "why": "let evaluates every initial value in the outer scope. let* is the one that "
                   "evaluates them one after another.",
        },
    ],
    "lambda_calculus": [
        {
            "q": "What does beta reduction do to a lambda expression?",
            "choices": [
                "It renames bound variables",
                "It replaces each bound occurrence of the parameter with the argument",
                "It removes lambdas that are never used",
                "It evaluates the argument and throws the function away",
            ],
            "ans": 1,
            "hint": "Try (λx. x x) y by hand and see what changes.",
            "why": "Applying (λx. B) to A gives B with A substituted for the bound x. Renaming is "
                   "alpha conversion, a different rule.",
        },
        {
            "q": "The Church encoding TRUE is λt.λf.t — which of its two arguments does it return?",
            "choices": [
                "The second argument, f",
                "Both, as a pair",
                "The first argument, t",
                "Neither, it returns itself",
            ],
            "ans": 2,
            "hint": "Apply TRUE to a and b and reduce one step at a time.",
            "why": "TRUE a b reduces to a, which is why a Church conditional can just apply the "
                   "boolean to its two branches.",
        },
    ],
    "llm_rag": [
        {
            "q": "What's the difference between a bi-encoder and a cross-encoder in retrieval?",
            "choices": [
                "A bi-encoder is slower but more accurate",
                "A cross-encoder produces the vectors stored in the index",
                "They are the same model under two names",
                "A bi-encoder embeds the question and chunk separately; a cross-encoder reads them together",
            ],
            "ans": 3,
            "hint": "One of them can be precomputed for every chunk in advance. Which one?",
            "why": "Bi-encoders let you embed every chunk once and compare by cosine. A cross-encoder "
                   "reads the pair together, which is more precise but too slow for the whole index, "
                   "so it re-scores only the top few.",
        },
        {
            "q": "A JSON schema can guarantee the shape of a model's reply — can it guarantee the reply is true?",
            "choices": [
                "Yes, constrained decoding makes replies factual",
                "No, a schema guarantees shape and not truth",
                "Yes, if every field is an enum",
                "Only when temperature is 0",
            ],
            "ans": 1,
            "hint": "Constrained decoding masks tokens that would break the grammar. Does it check facts?",
            "why": "The grammar only rules out malformed output. A well-formed reply can still be "
                   "wrong, which is why answers stay grounded in retrieved text.",
        },
    ],
}

# Give every question a stable id ("prolog:1") and remember its unit.
QUIZ_BANK = {
    unit: [dict(item, id=f"{unit}:{i}", unit=unit) for i, item in enumerate(items)]
    for unit, items in _RAW.items()
}
_BY_ID = {q["id"]: q for items in QUIZ_BANK.values() for q in items}


def find(quiz_id):
    """The full question (including the answer) for an id like 'prolog:1', or None."""
    return _BY_ID.get(quiz_id)


def public(question):
    """The part of a question that is safe to send to the browser before it is answered."""
    return {
        "id": question["id"],
        "topic": question["unit"],
        "unit": UNIT_NAMES[question["unit"]],
        "question": question["q"],
        "choices": list(question["choices"]),
        "hint": question["hint"],
    }
