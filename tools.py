"""Exact tools, offered to the model as tool calls so it never has to guess at them: heap
arithmetic, a mergesort trace, weakest preconditions, beta reduction, and a Prolog trace
with and without the cut. Every tool returns plain JSON-able data; the chat window turns the
step lists into interactive steppers.
"""
import re


# --------------------------------------------------------------------------- heaps

def heap_parent_index(i: int) -> int:
    """The 1-based parent index of position i in a binary heap."""
    return i // 2


def simulate_heap_insert(heap: list, key: int) -> dict:
    """Insert key into a 1-based min-heap and sift it up; returns the resulting array and the path taken."""
    a = [None] + list(heap) + [key]
    k = len(a) - 1
    path = [k]
    while k > 1 and a[k] < a[k // 2]:
        a[k], a[k // 2] = a[k // 2], a[k]
        k //= 2
        path.append(k)
    return {"result": a[1:], "path": path}


# --------------------------------------------------------------------------- mergesort

def trace_mergesort(array: list) -> dict:
    """Mergesort array, recording every split and merge exactly, for a worked example."""
    steps = []

    def merge(left, right):
        result, i, j = [], 0, 0
        while i < len(left) and j < len(right):
            if left[i] <= right[j]:
                result.append(left[i]); i += 1
            else:
                result.append(right[j]); j += 1
        result.extend(left[i:])
        result.extend(right[j:])
        return result

    def sort(a, depth):
        if len(a) <= 1:
            return a
        mid = len(a) // 2
        left, right = a[:mid], a[mid:]
        steps.append({"type": "split", "depth": depth, "array": a, "left": left, "right": right})
        sorted_left = sort(left, depth + 1)
        sorted_right = sort(right, depth + 1)
        merged = merge(sorted_left, sorted_right)
        steps.append({"type": "merge", "depth": depth, "left": sorted_left, "right": sorted_right, "result": merged})
        return merged

    result = sort(list(array), 0)
    return {"result": result, "steps": steps}


# --------------------------------------------------------------------------- weakest precondition

_ASSIGN = re.compile(r"^\s*([A-Za-z_]\w*)\s*:=\s*(.+?)\s*;?\s*$")


def weakest_precondition(statements: list, post: str) -> dict:
    """The weakest precondition of a sequence of assignments for a postcondition, by pure
    substitution (no simplification). Statements are handled from last to first."""
    if isinstance(statements, str):
        statements = [s for s in statements.split(";") if s.strip()]
    parsed = []
    for s in statements:
        m = _ASSIGN.match(str(s))
        if not m:
            raise ValueError(f"not an assignment of the form 'x := e': {s!r}")
        parsed.append((m.group(1), m.group(2).strip().rstrip(",.")))
    post = re.sub(r"^\s*\{\s*|\s*\}\s*$", "", str(post)).strip()
    if not parsed or not post:
        raise ValueError("need at least one assignment and a postcondition")

    cur = post
    steps = [{
        "idx": -1, "before": cur, "parts": [{"t": cur, "hl": False}], "count": 0,
        "note": "Assignment rule: wp(x := e, Q) is Q with e written in place of x. "
                "Statements are handled from last to first.",
    }]
    for i in range(len(parsed) - 1, -1, -1):
        var, expr = parsed[i]
        simple = re.fullmatch(r"[A-Za-z_0-9]+", expr) is not None
        pieces = re.split(rf"\b{re.escape(var)}\b", cur)
        parts, nxt = [], ""
        for j, piece in enumerate(pieces):
            if piece:
                parts.append({"t": piece, "hl": False})
            nxt += piece
            if j < len(pieces) - 1:
                left = piece.rstrip()[-1:]
                right = pieces[j + 1].lstrip()[:1]
                wrap = (not simple) and (left in set("*/%-^") and left != "" or right in set("*/%^") and right != "")
                rep = f"({expr})" if wrap else expr
                parts.append({"t": rep, "hl": True})
                nxt += rep
        count = len(pieces) - 1
        if count:
            what = "the one occurrence" if count == 1 else f"all {count} occurrences"
            note = f"Replace {what} of {var} with {expr}."
        else:
            note = f"{var} does not appear in the formula, so it stays as it is."
        steps.append({"idx": i, "before": cur, "parts": parts, "count": count, "note": note})
        cur = nxt
    return {
        "pre": cur,
        "post": post,
        "statements": [f"{v} := {e}" for v, e in parsed],
        "steps": steps,
    }


# --------------------------------------------------------------------------- lambda calculus

LAMBDA_DEFS = {
    "TRUE": "λt. λf. t", "FALSE": "λt. λf. f", "AND": "λp. λq. p q p", "OR": "λp. λq. p p q",
    "NOT": "λp. λa. λb. p b a", "ZERO": "λf. λx. x", "SUCC": "λn. λf. λx. f (n f x)",
}
_LC_TOKEN = re.compile(r"\s*([λ\\.()]|[A-Za-z_][A-Za-z0-9_']*)")


class _Node:
    """A term: kind 'v' (name n), 'l' (parameter p, body b) or 'a' (function f, argument x).
    Compared by identity, so a print can highlight the exact redex that was contracted."""
    __slots__ = ("t", "n", "p", "b", "f", "x")

    def __init__(self, t, n=None, p=None, b=None, f=None, x=None):
        self.t, self.n, self.p, self.b, self.f, self.x = t, n, p, b, f, x


def _lc_tokens(s):
    out, pos = [], 0
    while pos < len(s):
        m = _LC_TOKEN.match(s, pos)
        if not m:
            if s[pos:].strip() == "":
                break
            raise ValueError(f'unexpected character "{s[pos:].strip()[0]}"')
        out.append("λ" if m.group(1) == "\\" else m.group(1))
        pos = m.end()
    return out


class _Lambda:
    """Parser, capture-avoiding substitution and normal-order (leftmost-outermost) reduction."""

    def __init__(self):
        self.renames = []
        self.macro = False

    # parsing
    def parse(self, src):
        toks = _lc_tokens(src)
        pos = [0]
        is_id = lambda t: bool(t) and re.match(r"[A-Za-z_]", t) is not None

        def lam():
            pos[0] += 1
            params = []
            while pos[0] < len(toks) and is_id(toks[pos[0]]):
                params.append(toks[pos[0]]); pos[0] += 1
            if not params:
                raise ValueError("expected a parameter after λ")
            if pos[0] >= len(toks) or toks[pos[0]] != ".":
                raise ValueError('expected "." after the parameters')
            pos[0] += 1
            body = term()
            for p in reversed(params):
                body = _Node("l", p=p, b=body)
            return body

        def atom():
            t = toks[pos[0]] if pos[0] < len(toks) else None
            if t == "(":
                pos[0] += 1
                e = term()
                if pos[0] >= len(toks) or toks[pos[0]] != ")":
                    raise ValueError('missing ")"')
                pos[0] += 1
                return e
            if is_id(t):
                pos[0] += 1
                if t in LAMBDA_DEFS:
                    self.macro = True
                    return self.parse(LAMBDA_DEFS[t])
                return _Node("v", n=t)
            return None

        def term():
            if pos[0] < len(toks) and toks[pos[0]] == "λ":
                return lam()
            f = atom()
            if f is None:
                raise ValueError("expected a term")
            while pos[0] < len(toks) and toks[pos[0]] != ")":
                if toks[pos[0]] == "λ":
                    f = _Node("a", f=f, x=lam())
                    break
                a = atom()
                if a is None:
                    break
                f = _Node("a", f=f, x=a)
            return f

        e = term()
        if pos[0] < len(toks):
            raise ValueError(f'unexpected "{toks[pos[0]]}"')
        return e

    # substitution and reduction
    def free(self, n, acc=None):
        acc = {} if acc is None else acc
        if n.t == "v":
            acc[n.n] = True
        elif n.t == "a":
            self.free(n.f, acc); self.free(n.x, acc)
        else:
            for k in self.free(n.b, {}):
                if k != n.p:
                    acc[k] = True
        return acc

    def subst(self, n, x, s):
        if n.t == "v":
            return s if n.n == x else n
        if n.t == "a":
            return _Node("a", f=self.subst(n.f, x, s), x=self.subst(n.x, x, s))
        if n.p == x:
            return n
        fv = self.free(s)
        if n.p in fv:
            used = dict(self.free(n.b)); used.update(fv)
            np_ = n.p + "'"
            while np_ in used:
                np_ += "'"
            self.renames.append(f"{n.p} to {np_}")
            return _Node("l", p=np_, b=self.subst(self.subst(n.b, n.p, _Node("v", n=np_)), x, s))
        return _Node("l", p=n.p, b=self.subst(n.b, x, s))

    def step(self, n):
        """Contract the leftmost-outermost redex: (new tree, the redex, what replaced it) or None."""
        if n.t == "a":
            if n.f.t == "l":
                res = self.subst(n.f.b, n.f.p, n.x)
                return res, n, res
            a = self.step(n.f)
            if a:
                return _Node("a", f=a[0], x=n.x), a[1], a[2]
            b = self.step(n.x)
            if b:
                return _Node("a", f=n.f, x=b[0]), b[1], b[2]
            return None
        if n.t == "l":
            r = self.step(n.b)
            return (_Node("l", p=n.p, b=r[0]), r[1], r[2]) if r else None
        return None

    # printing, as a list of {t, hl} segments (hl marks the highlighted subterm)
    def segments(self, root, hl_node):
        segs = []

        def emit(n, ctx, in_hl):
            hl = in_hl or n is hl_node
            if n.t == "v":
                segs.append({"t": n.n, "hl": hl}); return
            if n.t == "l":
                paren = ctx in ("fun", "arg")
                if paren:
                    segs.append({"t": "(", "hl": hl})
                segs.append({"t": f"λ{n.p}. ", "hl": hl})
                emit(n.b, "top", hl)
                if paren:
                    segs.append({"t": ")", "hl": hl})
                return
            paren = ctx == "arg"
            if paren:
                segs.append({"t": "(", "hl": hl})
            emit(n.f, "fun", hl)
            segs.append({"t": " ", "hl": hl})
            emit(n.x, "arg", hl)
            if paren:
                segs.append({"t": ")", "hl": hl})

        emit(root, "top", False)
        return segs

    def text(self, n):
        return "".join(s["t"] for s in self.segments(n, None))


def beta_reduce(term: str) -> dict:
    """Reduce an untyped lambda term to normal form (at most 30 steps), leftmost-outermost first,
    recording every step. Church names such as TRUE, FALSE, AND, OR, NOT, ZERO and SUCC expand
    to their definitions."""
    lc = _Lambda()
    tree = lc.parse(term)
    macros = lc.macro
    steps, cur, count, normal = [], tree, 0, False
    while True:
        lc.renames = []
        r = lc.step(cur)
        if r is None:
            normal = True
            break
        node, redex, result = r
        steps.append({
            "before": lc.segments(cur, redex),
            "after": lc.segments(node, result),
            "renamed": ", ".join(lc.renames),
            "none": False,
        })
        cur = node
        count += 1
        if count >= 30 or len(lc.text(cur)) > 400:
            break
    if not normal:
        lc.renames = []
        normal = lc.step(cur) is None
    if not steps:
        steps.append({"before": lc.segments(tree, None), "after": [], "renamed": "", "none": True})
    return {
        "steps": steps, "count": count, "normal": normal,
        "final": lc.text(cur), "term": lc.text(tree), "macros": macros,
    }


# --------------------------------------------------------------------------- Prolog

PROLOG_PROGRAMS = {
    "max": {"title": "max/3", "clauses": ["max(X, Y, X) :- X >= Y, !.", "max(_, Y, Y)."]},
    "classify": {"title": "classify/2", "clauses": [
        "classify(N, neg) :- N < 0, !.",
        "classify(N, zero) :- N =:= 0, !.",
        "classify(N, pos) :- N > 0.",
    ]},
}
_PL_OPS = ["<", ">", ">=", "=<", "=:="]
_PL_TOKEN = re.compile(r"\s*(?:(:-|=:=|=<|>=|[<>(),.!])|([A-Z_][A-Za-z0-9_]*)|([a-z][A-Za-z0-9_]*)|(-?\d+))")


def _pl_tokens(s):
    out, pos = [], 0
    while pos < len(s):
        m = _PL_TOKEN.match(s, pos)
        if not m:
            if s[pos:].strip() == "":
                break
            raise ValueError("unexpected input in the Prolog program")
        if m.group(1):
            out.append(("p", m.group(1)))
        elif m.group(2):
            out.append(("var", m.group(2)))
        elif m.group(3):
            out.append(("atom", m.group(3)))
        else:
            out.append(("num", m.group(4)))
        pos = m.end()
    return out


def _pl_parse_clause(src, anon):
    toks = _pl_tokens(src)
    pos = [0]

    def peek():
        return toks[pos[0]] if pos[0] < len(toks) else None

    def term():
        t = peek()
        pos[0] += 1
        if t is None:
            raise ValueError("unexpected end")
        kind, val = t
        if kind == "num":
            return {"k": "num", "v": int(val)}
        if kind == "var":
            if val == "_":
                anon[0] += 1
                return {"k": "var", "v": f"_{anon[0] - 1}"}
            return {"k": "var", "v": val}
        if kind == "atom":
            nxt = peek()
            if nxt and nxt[1] == "(":
                pos[0] += 1
                args = [term()]
                while peek() and peek()[1] == ",":
                    pos[0] += 1
                    args.append(term())
                if not peek() or peek()[1] != ")":
                    raise ValueError("missing )")
                pos[0] += 1
                return {"k": "cmp", "f": val, "args": args}
            return {"k": "atom", "v": val}
        raise ValueError(f"unexpected {val}")

    def goal():
        if peek() and peek()[1] == "!":
            pos[0] += 1
            return {"k": "cut"}
        a = term()
        op = peek()
        if op and op[0] == "p" and op[1] in _PL_OPS:
            pos[0] += 1
            return {"k": "cmp", "f": op[1], "args": [a, term()]}
        return a

    head = term()
    body = []
    if peek() and peek()[1] == ":-":
        pos[0] += 1
        body.append(goal())
        while peek() and peek()[1] == ",":
            pos[0] += 1
            body.append(goal())
    if not peek() or peek()[1] != ".":
        raise ValueError('missing "." at the end of a clause')
    return {"head": head, "body": body}


def _pl_rename(t, u):
    if t["k"] == "var":
        return {"k": "var", "v": f"{t['v']}_{u}"}
    if t["k"] == "cmp":
        return {"k": "cmp", "f": t["f"], "args": [_pl_rename(a, u) for a in t["args"]]}
    return t


def _pl_vars(t, acc):
    if t["k"] == "var":
        if not re.fullmatch(r"_\d*", t["v"]) and t["v"] not in acc:
            acc.append(t["v"])
    elif t["k"] == "cmp":
        for a in t["args"]:
            _pl_vars(a, acc)
    return acc


def _pl_walk(t, env):
    while t["k"] == "var" and t["v"] in env:
        t = env[t["v"]]
    return t


def _pl_unify(a, b, env):
    a, b = _pl_walk(a, env), _pl_walk(b, env)
    if a["k"] == "var":
        if b["k"] == "var" and a["v"] == b["v"]:
            return env
        e = dict(env); e[a["v"]] = b
        return e
    if b["k"] == "var":
        e = dict(env); e[b["v"]] = a
        return e
    if a["k"] != b["k"]:
        return None
    if a["k"] in ("num", "atom"):
        return env if a["v"] == b["v"] else None
    if a["f"] != b["f"] or len(a["args"]) != len(b["args"]):
        return None
    e = env
    for x, y in zip(a["args"], b["args"]):
        e = _pl_unify(x, y, e)
        if e is None:
            return None
    return e


def _pl_show(t, env):
    t = _pl_walk(t, env)
    if t["k"] == "num":
        return str(t["v"])
    if t["k"] == "atom":
        return t["v"]
    if t["k"] == "var":
        n = re.sub(r"_\d+$", "", t["v"])
        return "_" if re.fullmatch(r"_\d*", n) else n
    if t["f"] in _PL_OPS:
        return f"{_pl_show(t['args'][0], env)} {t['f']} {_pl_show(t['args'][1], env)}"
    return t["f"] + "(" + ", ".join(_pl_show(a, env) for a in t["args"]) + ")"


def _pl_compare(op, a, b):
    return {"<": a < b, ">": a > b, ">=": a >= b, "=<": a <= b, "=:=": a == b}[op]


def _pl_run(clause_srcs, query_text, use_cut):
    anon = [0]
    clauses = [{"n": i + 1, "src": s.rstrip().rstrip("."), "c": _pl_parse_clause(s, anon)}
               for i, s in enumerate(clause_srcs)]
    q = _pl_parse_clause(query_text.rstrip().rstrip(".") + ".", anon)["head"]
    qvars = _pl_vars(q, [])
    events, sols = [], []
    counters = {"frame": 0, "uid": 0}

    def ev(depth, kind, text):
        events.append({"depth": depth, "kind": kind, "text": text})

    def solve(goals, env, depth):
        if len(events) > 90 or depth > 24:
            return None
        if not goals:
            bind = ", ".join(f"{v} = {_pl_show({'k': 'var', 'v': v}, env)}" for v in qvars) or "true"
            sols.append(bind)
            ev(depth, "sol", bind)
            return None
        g, rest = goals[0], goals[1:]
        t = g["t"]
        if t["k"] == "cut":
            if not use_cut:
                ev(depth, "try", "! ignored (cut removed)")
                return solve(rest, env, depth)
            ev(depth, "cut", "! commits to this clause")
            r = solve(rest, env, depth)
            return r or {"cut_to": g["frame"]}
        if t["k"] == "cmp" and t["f"] in _PL_OPS:
            a, b = _pl_walk(t["args"][0], env), _pl_walk(t["args"][1], env)
            if a["k"] != "num" or b["k"] != "num":
                ev(depth, "fail", "cannot compare unbound values")
                return None
            ok = _pl_compare(t["f"], a["v"], b["v"])
            ev(depth, "ok" if ok else "fail", f"{a['v']} {t['f']} {b['v']}" + ("" if ok else " is false"))
            return solve(rest, env, depth) if ok else None
        counters["frame"] += 1
        frame = counters["frame"]
        ev(depth, "call", _pl_show(t, env))
        cands = [c for c in clauses if t["k"] == "cmp" and c["c"]["head"]["k"] == "cmp"
                 and c["c"]["head"]["f"] == t["f"] and len(c["c"]["head"]["args"]) == len(t["args"])]
        for i, cand in enumerate(cands):
            counters["uid"] += 1
            u = counters["uid"]
            head = _pl_rename(cand["c"]["head"], u)
            body = [_pl_rename(b, u) for b in cand["c"]["body"]]
            e2 = _pl_unify(t, head, env)
            ev(depth + 1, "try", f"clause {cand['n']}: {cand['src']}")
            if e2 is None:
                ev(depth + 2, "fail", "head does not unify")
                continue
            res = solve([{"t": b, "frame": frame} for b in body] + rest, e2, depth + 2)
            if res and res.get("cut_to") == frame:
                for later in cands[i + 1:]:
                    ev(depth + 1, "pruned", f"clause {later['n']}: {later['src']}")
                return None
            if res:
                return res
        return None

    solve([{"t": q, "frame": 0}], {}, 0)
    ev(0, "done", f"{len(sols)} " + ("answer" if len(sols) == 1 else "answers"))
    return {"events": events, "sols": sols}


def trace_prolog(query: str, program: list = None) -> dict:
    """Run a Prolog query against a small program (facts, rules, comparisons and the cut) and
    record every call, clause try, failure, cut and answer, once with the cut and once without.
    If no program is given, the built-in max/3 or classify/2 is used, chosen by the query."""
    query = str(query).strip().rstrip(".")
    if program:
        clauses = [str(c).strip() for c in program if str(c).strip()]
        title = "program"
    else:
        name = re.match(r"\s*([a-z][A-Za-z0-9_]*)", query)
        built_in = PROLOG_PROGRAMS.get(name.group(1) if name else "")
        if not built_in:
            raise ValueError("no program given, and the query is not max(...) or classify(...)")
        clauses, title = built_in["clauses"], built_in["title"]
    on = _pl_run(clauses, query, True)
    off = _pl_run(clauses, query, False)
    return {"query": query, "title": title, "clauses": clauses,
            "with_cut": on, "without_cut": off}


# --------------------------------------------------------------------------- registry

TOOLS = [
    {"type": "function", "function": {
        "name": "heap_parent_index",
        "description": "The 1-based parent index of position i in a binary heap.",
        "parameters": {"type": "object", "required": ["i"],
                       "properties": {"i": {"type": "integer"}}},
    }},
    {"type": "function", "function": {
        "name": "simulate_heap_insert",
        "description": "Insert a key into a 1-based min-heap and return the resulting array and the "
                        "path the key took while sifting up.",
        "parameters": {"type": "object", "required": ["heap", "key"],
                       "properties": {"heap": {"type": "array", "items": {"type": "integer"}},
                                      "key": {"type": "integer"}}},
    }},
    {"type": "function", "function": {
        "name": "trace_mergesort",
        "description": "Mergesort an array and record every split and merge step exactly, to show a "
                        "worked example of mergesort. Use a small array (6-8 small distinct integers) "
                        "unless the student gave specific numbers.",
        "parameters": {"type": "object", "required": ["array"],
                       "properties": {"array": {"type": "array", "items": {"type": "integer"}}}},
    }},
    {"type": "function", "function": {
        "name": "weakest_precondition",
        "description": "Compute the weakest precondition of a sequence of assignments for a "
                        "postcondition, by substitution, and record every step. Give the statements "
                        "in program order, each as 'x := expression', and the postcondition as text.",
        "parameters": {"type": "object", "required": ["statements", "post"],
                       "properties": {"statements": {"type": "array", "items": {"type": "string"}},
                                      "post": {"type": "string"}}},
    }},
    {"type": "function", "function": {
        "name": "beta_reduce",
        "description": "Reduce an untyped lambda calculus term to normal form, leftmost-outermost "
                        "first, and record every beta step. Write λ as \\ or λ, with a dot after the "
                        "parameters, for example (\\x. x x) y. TRUE, FALSE, AND, OR, NOT, ZERO and "
                        "SUCC are available as Church encodings.",
        "parameters": {"type": "object", "required": ["term"],
                       "properties": {"term": {"type": "string"}}},
    }},
    {"type": "function", "function": {
        "name": "trace_prolog",
        "description": "Trace a Prolog query step by step, once with the cut and once with the cut "
                        "removed, to show what a cut prunes. Without a program, max/3 and "
                        "classify/2 are built in, for example query 'max(3, 1, M)' or "
                        "'classify(-2, C)'. Otherwise pass the clauses as strings.",
        "parameters": {"type": "object", "required": ["query"],
                       "properties": {"query": {"type": "string"},
                                      "program": {"type": "array", "items": {"type": "string"}}}},
    }},
]

DISPATCH = {
    "heap_parent_index": heap_parent_index,
    "simulate_heap_insert": simulate_heap_insert,
    "trace_mergesort": trace_mergesort,
    "weakest_precondition": weakest_precondition,
    "beta_reduce": beta_reduce,
    "trace_prolog": trace_prolog,
}


def run_tool(name, args):
    """Run a tool by name. A bad call (wrong arguments, an unparsable term) comes back as
    {"error": ...} so the model can correct itself instead of the whole turn failing."""
    if name not in DISPATCH:
        return {"error": f"unknown tool {name!r}"}
    try:
        return DISPATCH[name](**(args or {}))
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


def model_view(name, result):
    """What the model sees of a tool result. The long step lists are for the chat window, not
    the model, so the heavy tools are boiled down to their answer."""
    if "error" in result:
        return result
    if name == "weakest_precondition":
        return {"precondition": result["pre"], "postcondition": result["post"],
                "statements": result["statements"]}
    if name == "beta_reduce":
        return {"normal_form": result["final"], "steps": result["count"], "terminated": result["normal"]}
    if name == "trace_prolog":
        return {"answers_with_cut": result["with_cut"]["sols"],
                "answers_without_cut": result["without_cut"]["sols"]}
    return result


if __name__ == "__main__":
    print(heap_parent_index(7))
    print(simulate_heap_insert([2, 5, 4, 15, 9, 6], 3))
    print(trace_mergesort([8, 3, 5, 1, 9, 2]))
    print(model_view("weakest_precondition", weakest_precondition(["x := x + 1", "y := x * 2"], "y > 4")))
    print(model_view("beta_reduce", beta_reduce("AND TRUE FALSE")))
    print(model_view("trace_prolog", trace_prolog("max(3, 1, M)")))
