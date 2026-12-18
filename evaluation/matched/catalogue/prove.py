"""Prove: the shared trees as tail-recursive Prove functions, built natively with `prove build`.

Prove has no loops (docs/lambdas.md: iteration that does not fit map, filter
or reduce is recursion with a `terminates` measure). Each `while` becomes a
helper `qNlM` that matches on the loop test, runs the body in the `true` arm
and calls itself in tail position; the optimizer turns that call into a C
`while` loop. A loop returns the one variable the code after it reads, or a
record `QNlM` when it returns several or can return early (`done` and
`answer`), as in the shared functional lowering. The `terminates` measure,
which the compiler requires but does not check, is read off the loop test
(`b - a` for `a < b`, `a - b` for `a > b`, else its first variable). An `if` is
`match test` with `true` and `_` arms and the code after it copied into both;
an `if` whose branches each assign one variable once is a binding to such a
`match`. Every assignment is a new immutable binding (`vi`, then `vi1`, ...).

`&&` and `||` compile to C's short-circuit operators. `s[i]` is
`code(at(s, i))` and `len(s)` is `length(s)`, both O(1) and inlined. The table
is `Array<Integer>:[Mutable]` from `array(257, 0)`, read with `get` and
written in place with `set` (docs/types.md); a loop returns it when it is the
loop's one result and leaves it out of a record, whose array fields 1.3.2
miscompiles, as the caller's binding already sees the writes. Integer is C
`int64_t`; `/` and `%` are C's. Verbs follow the checker: `derives` unless a
function allocates or takes the table, then `creates`. The driver recurses
over argv in an `outputs` function and parses with `integer(a)!`.

`prove build` rewrites the source through its formatter, so the emitter writes
exactly that output (90 columns, the same wrapping). The formatter gives `%` no
precedence and drops the parentheses of `(a + b) % m`, so an operand of `%`
that needs them is bound to a temporary `tN` first. The project file is the
`prove new` one and the build its default release (`-O2 -flto`, runtime checks
elided under PROVE_RELEASE). The release's native `proof` binary embeds a
Python that cannot start on this host and runs the same `build_project`
through it, so the wheel's `prove` CLI is used directly.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from ..functional import live, writes
from . import step

NAME = "Prove"
KEY = "prove"
NOTE = "Compiles to C with prove build at its defaults (-O2, LTO, release mode without runtime bounds checks). Loops become tail calls, which compile back to C loops."
VERSION = "1.3.2"
SOURCE = "https://code.botwork.se/Botwork/prove"
REVISION = "206904ce59630856c4d945a126da3f5e0ca34884"
LICENSE = "Apache-2.0"
TOOL = "venv/bin/prove"
DIGEST = "b1e4aa2197891d8309bbca4da9b8bc94a61756aa9179d243ee181e86c79d690b"
ARTIFACT = "dist/suite"
LAUNCH = ["./dist/suite"]
RUN_ENV = {}

WIDTH = 90
OPS = {
    ast.Add: "+",
    ast.Sub: "-",
    ast.Mult: "*",
    ast.FloorDiv: "/",
    ast.Mod: "%",
    ast.Eq: "==",
    ast.NotEq: "!=",
    ast.Lt: "<",
    ast.LtE: "<=",
    ast.Gt: ">",
    ast.GtE: ">=",
    ast.And: "&&",
    ast.Or: "||",
}
# The formatter's binding strengths (formatter.py); `%` is missing, so it is 0.
PREC = {"||": 1, "&&": 2, "==": 3, "!=": 3, "<": 4, ">": 4, "<=": 4, ">=": 4}
PREC |= {"+": 6, "-": 6, "*": 7, "/": 7}
TABLE = "Array<Integer>:[Mutable]"
ALLOCATING = {"length", "code", "at", "array"}


def typ(name):
    return {"s": "String", "table": TABLE}.get(name, "Integer")


# Expressions are names (str), ("neg", e), ("call", f, args) or ("bin", op, l, r).
def show(e, level, outer=0):
    """Render one expression as the formatter does at indent level `level`."""
    if isinstance(e, str):
        return e
    if e[0] == "neg":
        return "-" + show(e[1], level, 99)
    if e[0] == "call":
        args = [show(a, level) for a in e[2]]
        text = f"{e[1]}({', '.join(args)})"
        if level * 4 + len(text) > WIDTH and len(args) > 1:
            return f"{e[1]}(\n    " + ",\n    ".join(args) + ")"
        return text
    prec = PREC.get(e[1], 0)
    text = f"{show(e[2], level, prec)} {e[1]} {show(e[3], level, prec + 1)}"
    return f"({text})" if prec < outer else text


def indent(text):
    return "\n".join("    " + line if line else line for line in text.splitlines())


# Statements are ("bind", name, type, value), ("match", subject, arms) or ("value", e).
def statement(st, level):
    if st[0] == "match":
        lines = [f"match {show(st[1], level)}"]
        lines += [indent(arm(pattern, stmts, level + 1)) for pattern, stmts in st[2]]
        return "\n".join(lines)
    if st[0] == "value":
        return show(st[1], level)
    value = st[3]
    text = statement(value, level) if value[0] == "match" else show(value, level)
    line = f"{st[1]} as {st[2]} = {text}"
    if level * 4 + len(line) > WIDTH and value[0] != "match":
        line = f"{st[1]} as {st[2]} =\n    {text}"
    return line


def arm(pattern, stmts, level):
    if len(stmts) == 1:
        text = f"{pattern} => {statement(stmts[0], level)}"
        if "\n" not in text and level * 4 + len(text) <= WIDTH:
            return text
    return "\n".join([f"{pattern} =>", *(indent(statement(s, level + 1)) for s in stmts)])


def function(verb, name, params, result, stmts, measure=None):
    pairs = [f"{p} {t}" for p, t in params]
    sig = f"{verb} {name}({', '.join(pairs)}) {result}"
    if len(sig) > WIDTH and len(pairs) > 1:
        sig = f"{verb} {name}(\n    " + ",\n    ".join(pairs) + f"\n) {result}"
    lines = [sig]
    if measure is not None:
        lines.append(f"  terminates: {show(measure, 0)}")
    lines.append("from")
    lines += [indent(statement(s, 1)) for s in stmts]
    return fold("\n".join(lines))


def fold(text):
    """The formatter's last pass: break lines over 90 columns at && then || then , then space."""
    out = []
    for line in text.split("\n"):
        if len(line) > WIDTH and not line.lstrip().startswith("//"):
            line = next(
                (f for sep in (" && ", " || ", ", ", " ") if (f := fold_at(line, sep))),
                line,
            )
        out.append(line)
    return "\n".join(out)


def fold_at(line, sep):
    content = line.lstrip(" ")
    base = len(line) - len(content)
    parts = content.split(sep)
    if len(parts) < 2:
        return None
    segments = [p + sep.rstrip() for p in parts[:-1]] + [parts[-1]]
    lines = [" " * base + segments[0]]
    for seg in segments[1:]:
        if len(lines[-1] + " " + seg) <= WIDTH:
            lines[-1] += " " + seg
        else:
            lines.append(" " * (base + 4) + seg)
    if max(map(len, lines)) >= len(line):
        return None
    return "\n".join(lines)


def faults(node):
    return any(
        isinstance(n, (ast.Subscript, ast.Call))
        or isinstance(n, ast.BinOp)
        and isinstance(n.op, (ast.FloorDiv, ast.Mod))
        for n in ast.walk(node)
    )


def guarded(st, env):
    """The variable an `if` only assigns, once in each branch that has statements."""
    names = set()
    for side in (st.body, st.orelse):
        if len(side) > 1 or side and not isinstance(side[0], (ast.Assign, ast.AugAssign)):
            return None
        for one in side:
            target = one.target if isinstance(one, ast.AugAssign) else one.targets[0]
            names.add(getattr(target, "id", None))
    key = names.pop() if len(names) == 1 else None
    return key if key in env and key != "table" else None


class Body:
    """Statements of one block, the names visible in it and its function's facts."""

    def __init__(self, fn, names):
        self.fn = fn
        self.names = set(names)
        self.stmts = []

    def fresh(self, base):
        name, k = base, 0
        while name in self.names:
            k += 1
            name = f"{base}{k}"
        self.names.add(name)
        return name

    def child(self):
        return Body(self.fn, self.names)


class Kernel:
    def __init__(self, task):
        self.name = "q" + str(list(TASKS).index(task))
        self.task = task
        self.helpers = []
        self.types = []
        self.loops = 0
        self.creates = set()

    def expr(self, node, env, b, guarded=False):
        val = lambda n, g=guarded: self.expr(n, env, b, g)
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            return env[node.id]
        if isinstance(node, ast.Call):
            b.fn["calls"].add("length")
            return ("call", "length", [val(node.args[0])])
        if isinstance(node, ast.Subscript):
            index = val(node.slice)
            if node.value.id == "table":
                return ("call", "get", [env["table"], index])
            b.fn["calls"] |= {"code", "at"}
            return ("call", "code", [("call", "at", [env["s"], index])])
        if isinstance(node, ast.UnaryOp):
            return ("neg", val(node.operand))
        if isinstance(node, ast.BoolOp):
            out = val(node.values[0])
            for value in node.values[1:]:
                out = ("bin", OPS[type(node.op)], out, val(value, True))
            return out
        if isinstance(node, ast.Compare):
            op, right = node.ops[0], node.comparators[0]
            return ("bin", OPS[type(op)], val(node.left), val(right))
        op = OPS[type(node.op)]
        left, right = val(node.left), val(node.right)
        if op == "%":
            # The formatter would drop the parentheses these operands need.
            if not isinstance(left, str) and left[0] == "bin" and left[1] in "+-":
                left = self.hoist(node.left, left, b, guarded)
            if not isinstance(right, str) and right[0] == "bin" and right[1] != "%":
                right = self.hoist(node.right, right, b, guarded)
        return ("bin", op, left, right)

    def hoist(self, node, e, b, guarded):
        if guarded and faults(node):
            raise ValueError(f"{self.task}: cannot hoist {ast.unparse(node)}")
        name = b.fresh("t")
        b.stmts.append(("bind", name, "Integer", e))
        return name

    def measure(self, test, env):
        node = test
        while isinstance(node, ast.BoolOp):
            node = node.values[0]
        scratch = Body({"calls": set()}, ())
        if isinstance(node, ast.Compare) and isinstance(node.ops[0], (ast.Lt, ast.LtE)):
            pair = (node.comparators[0], node.left)
        elif isinstance(node, ast.Compare) and isinstance(node.ops[0], (ast.Gt, ast.GtE)):
            pair = (node.left, node.comparators[0])
        else:
            first = next(n for n in ast.walk(test) if isinstance(n, ast.Name))
            return self.expr(first, env, scratch)
        big, small = (self.expr(n, env, scratch) for n in pair)
        out = big if small == "0" else ("bin", "-", big, small)
        if scratch.stmts:
            raise ValueError(f"{self.task}: measure needs a temporary")
        return out

    def block(self, statements, env, end, parent, b):
        if not statements:
            b.stmts += end(env, b)
            return
        st, *rest = statements
        if isinstance(st, ast.Return):
            b.stmts += parent(self.expr(st.value, env, b), b)
        elif isinstance(st, ast.While):
            self.loop(st, rest, env, end, parent, b)
        elif isinstance(st, ast.If):
            self.branch(st, rest, env, end, parent, b)
        else:
            key, value = self.assignment(st, env, b)
            name = b.fresh("v" + key)
            b.stmts.append(("bind", name, typ(key), value))
            self.block(rest, {**env, key: name}, end, parent, b)

    def assignment(self, st, env, b, guarded=False):
        target = st.target if isinstance(st, ast.AugAssign) else st.targets[0]
        if isinstance(target, ast.Name) and target.id == "table":
            b.fn["calls"].add("array")
            return "table", ("call", "array", ["257", "0"])
        value = self.expr(st.value, env, b, guarded)
        if isinstance(st, ast.AugAssign):
            value = ("bin", OPS[type(st.op)], self.expr(target, env, b), value)
        if isinstance(target, ast.Subscript):
            index = self.expr(target.slice, env, b, guarded)
            return "table", ("call", "set", [env["table"], index, value])
        return target.id, value

    def branch(self, st, rest, env, end, parent, b):
        test = self.expr(st.test, env, b)
        key = guarded(st, env)
        if key:
            arms = []
            for pattern, side in (("true", st.body), ("_", st.orelse)):
                value = self.assignment(side[0], env, b, True)[1] if side else env[key]
                arms.append((pattern, [("value", value)]))
            name = b.fresh("v" + key)
            b.stmts.append(("bind", name, "Integer", ("match", test, arms)))
            self.block(rest, {**env, key: name}, end, parent, b)
            return
        yes, no = b.child(), b.child()
        self.block(st.body + rest, env, end, parent, yes)
        self.block(st.orelse + rest, env, end, parent, no)
        b.stmts.append(("match", test, [("true", yes.stmts), ("_", no.stmts)]))

    def loop(self, node, rest, env, end, parent, b):
        self.loops += 1
        key = f"{self.name}l{self.loops}"
        record = key.capitalize()
        outputs = sorted(writes(node.body) & live(rest, end.live))
        args = sorted(env.keys() & live([node], outputs))
        early = any(isinstance(v, ast.Return) for v in ast.walk(node))
        if "table" in outputs and (len(outputs) > 1 or early):
            outputs.remove("table")
        single = len(outputs) == 1 and not early
        if not outputs and not early:
            raise ValueError(f"{self.task}: a loop with no result")
        nested = {n: "v" + n for n in args}

        def leave(state, answer=None):
            if single:
                return [("value", state.get(outputs[0], "0"))]
            fn["calls"].add(record)
            values = [state.get(n, "0") if answer is None else "0" for n in outputs]
            if early:
                values += ["false", "0"] if answer is None else ["true", answer]
            return [("value", ("call", record, values))]

        def again(state, _):
            return [("value", ("call", key, [state[n] for n in args]))]

        again.live = set(args)
        fn = {"calls": set()}
        top = Body(fn, nested.values())
        test = self.expr(node.test, nested, top)
        step = top.child()
        self.block(node.body, nested, again, lambda value, _: leave(nested, value), step)
        top.stmts.append(("match", test, [("true", step.stmts), ("_", leave(nested))]))
        params = [(nested[n], typ(n)) for n in args]
        result = typ(outputs[0]) if single else record
        verb = self.verb(fn, params, key)
        measure = self.measure(node.test, nested)
        self.helpers.append(function(verb, key, params, result, top.stmts, measure))
        if not single:
            fields = [(f"v{n}", typ(n)) for n in outputs]
            fields += [("done", "Boolean"), ("answer", "Integer")] if early else []
            self.types.append("\n".join([f"type {record} is", *(f"  {f} {t}" for f, t in fields)]))
        call = ("call", key, [env[n] for n in args])
        b.fn["calls"].add(key)
        if single:
            name = b.fresh("v" + outputs[0])
            b.stmts.append(("bind", name, result, call))
            self.block(rest, {**env, outputs[0]: name}, end, parent, b)
            return
        tmp = b.fresh("r")
        b.stmts.append(("bind", tmp, record, call))
        after = {**env, **{n: f"{tmp}.v{n}" for n in outputs}}
        if not early:
            self.block(rest, after, end, parent, b)
            return
        later = b.child()
        self.block(rest, after, end, parent, later)
        arms = [("true", parent(f"{tmp}.answer", b)), ("_", later.stmts)]
        b.stmts.append(("match", f"{tmp}.done", arms))

    def verb(self, fn, params, key):
        allocates = fn["calls"] & (ALLOCATING | self.creates) or any(
            c[0] == "Q" for c in fn["calls"]
        )
        if allocates or any(t == TABLE for _, t in params):
            self.creates.add(key)
            return "creates"
        return "derives"

    def render(self):
        arg = "n" if self.task in NUMERIC else "s"
        fn = {"calls": set()}
        top = Body(fn, ["v" + arg])

        def missing(env, b):
            raise ValueError(self.task)

        missing.live = set()
        self.block(body(self.task), {arg: "v" + arg}, missing, lambda v, b: [("value", v)], top)
        params = [("v" + arg, typ(arg))]
        verb = self.verb(fn, params, self.name)
        kernel = function(verb, self.name, params, "Integer", top.stmts)
        return "\n\n".join([*self.helpers, kernel]), self.types


@cache
def rendered():
    return {t: Kernel(t).render() for t in TASKS}


def kernels():
    return {t: text for t, (text, _) in rendered().items()}


HEADER = '''module Main
  narrative: """The 96 kernels of Metal's matched CLI study and their driver."""
  System inputs process outputs console
  Types creates string integer code
  Text creates length
  Character creates at
  Sequence derives get set creates array length'''

DRIVER = '''outputs answers(k Integer, args List<String>, i Integer)!
  terminates: length(args) - i
from
    match i < length(args)
        true =>
            console(string(run(k, get(args, i))!))
            answers(k, args, i + 1)!
        _ => Unit

main() Result<Unit, Error>!
from
    args as List<String> = process()
    answers(integer(get(args, 1))!, args, 2)!'''


def dispatch():
    arms = []
    for i, t in enumerate(TASKS):
        arg = "integer(a)!" if t in NUMERIC else "a"
        arms.append(f"        {i} => q{i}({arg})")
    head = "transforms run(k Integer, a String) Integer!\nfrom"
    return "\n".join([head, "    match k", *arms, "        _ => 0"])


def files():
    types = [ty for _, records in rendered().values() for ty in records]
    header = "\n\n".join([HEADER, *("  " + ty.replace("\n", "\n  ") for ty in types)])
    parts = [header, *kernels().values(), dispatch(), DRIVER]
    return {"prove.toml": PROJECT, "main.prv": "\n\n".join(parts) + "\n"}


# The prove.toml that `prove new suite` writes (project.py), defaults unchanged.
PROJECT = """[package]
name = "suite"
version = "0.1.0"
authors = []
license = ""

[build]
target = "native"
optimize = true
mutate = true
debug = false

[test]
property_rounds = 1000

[style]
line_length = 90
"""


def build(folder, tools):
    """`prove build` formats, checks and optimizes main.prv, emits C and links it at -O2 -flto."""
    prove = tools / TOOL
    if step([prove, "--version"], cwd=folder).split() != ["prove,", "version", VERSION]:
        raise ValueError(f"expected prove {VERSION} at {prove}")
    source = (folder / "main.prv").read_text()
    step([prove, "build", "."], cwd=folder)
    if (folder / "main.prv").read_text() != source:
        raise ValueError("prove build reformatted main.prv")
    return [ARTIFACT]
