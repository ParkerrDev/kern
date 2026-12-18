"""Tacit: the shared trees as one Tacit-Lite expression, compiled natively with `tacit compile`.

Tacit-Lite has no process argument vector by design (the primer's portable
programs read stdin), so the launch delivers k and the inputs as lines on
stdin. A program is one expression: every kernel is a `let`-bound lambda
and the driver follows. A `while` is the documented bounded-stack loop,
`@loop init (lambda state. if test then ... @loop-step next else
@loop-exit state)`, whose state is the one variable it changes, or else a
record of those variables; a loop with an early `return` also carries
`done` and `answer`, and the code after it tests `done`. Reassignment is a
new `let` of the same `v` name. An `if` without a `return` is bound to the
variables it changes (one name, or a record); an `if` with one carries the
rest of the block into its branches. Tacit has no `and` or `or`, so `a and
b` is `if a then b else @eq 1 0` and `a or b` is `if a then @eq 1 1 else
b`, the corpus references' own spelling of false and true. A string is a
byte buffer, which has no length: the driver copies each input into one
and passes its length beside it as `vlength`, so a string kernel is
`lambda vs. lambda vlength.` and needs the documented type and effect
annotation of a direct helper with a buffer parameter. The scratch table
is the compatibility Int vector `@i64-alloc 257` (the typed `i64vec` holds
`i64` values that Int arithmetic rejects), zeroed by a loop because
allocations are not cleared. There is no formatter (`tacit render` only
views canonical `.tac` files, nesting each `let` one level deeper), so the
layout follows the primer and the repository's corpus references. `tacit
compile` has no optimisation setting: it is the one documented build.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from ..functional import live, writes
from . import step

NAME = "Tacit"
KEY = "tacit"
NOTE = "Native build through LLVM, which Tacit always runs without optimisation. Reads its inputs on stdin."
VERSION = "0.7.10"
SOURCE = "https://github.com/weetster/tacit"
REVISION = "316414ebc2a44dce7b8c6cc4974542a8e7de337f"
LICENSE = "MIT OR Apache-2.0"
TOOL = "bin/tacit"
DIGEST = "3a26a5e805256989ca4cbd6fb71400c1fdc7b9fd96ff4f20b374161286fbcdb2"
ARTIFACT = "suite"
LAUNCH = ["./suite"]
RUN_ENV = {}
INPUT = "stdin"

WIDTH = 100
FALSE, TRUE = "@eq 1 0", "@eq 1 1"
OPS = {
    ast.Add: "@add",
    ast.Sub: "@sub",
    ast.Mult: "@mul",
    ast.FloorDiv: "@div",
    ast.Mod: "@mod",
    ast.Eq: "@eq",
    ast.NotEq: "@ne",
    ast.Lt: "@lt",
    ast.LtE: "@le",
    ast.Gt: "@gt",
    ast.GtE: "@ge",
}
COMPOUND = ("let ", "if ", "match ", "lambda ")
ZERO = """let _ = @loop 0 (lambda j.
  if @lt j 257 then
    (let _ = @i64-set vtable j 0 in
     @loop-step (@add j 1))
  else @loop-exit j)"""


def indent(text, pad="  "):
    return "\n".join(pad + line if line else line for line in text.split("\n"))


def hang(text, pad):
    first, *rest = text.split("\n")
    return "\n".join([first, *(pad + line for line in rest)])


def paren(text):
    return "(" + hang(text, " ") + ")"


def atom(text):
    return text if " " not in text or text.startswith("{") else f"({text})"


def call(head, *args):
    return " ".join([head, *map(atom, args)])


def nested(text):
    return paren(text) if text.startswith("if ") else text


def compound(text):
    return "\n" in text or text.startswith(COMPOUND)


def chain(lets, value):
    return "\n".join([*(f"{line} in" for line in lets), value])


def record(fields):
    return "{" + ", ".join(f"{k}: {v}" for k, v in fields) + "}"


def returns(node):
    return any(isinstance(n, ast.Return) for n in ast.walk(node))


def cond(test, yes, no, tail):
    """An `if` as the primer and corpus lay it out; `tail` lets the else run on unparenthesized."""
    test = nested(test)
    if not compound(yes) and not compound(no):
        line = f"if {test} then {yes} else {no}"
        if len(line) <= WIDTH:
            return line
    rest = no if tail or not compound(no) else paren(no)
    if not compound(yes) and compound(no):
        return f"if {test} then {yes} else\n" + indent(rest)
    head = f"if {test} then\n" + indent(paren(yes) if compound(yes) else yes)
    if not compound(no):
        return f"{head}\nelse {no}"
    return f"{head}\nelse\n" + indent(rest)


def expr(node, env):
    if isinstance(node, ast.Constant):
        return str(node.value)
    if isinstance(node, ast.Name):
        return env[node.id]
    if isinstance(node, ast.Call):
        return "vlength"
    if isinstance(node, ast.Subscript):
        head = "@buf-get" if node.value.id == "s" else "@i64-get"
        return call(head, expr(node.value, env), expr(node.slice, env))
    if isinstance(node, ast.UnaryOp):
        if isinstance(node.operand, ast.Constant):
            return f"-{node.operand.value}"
        return call("@sub", "0", expr(node.operand, env))
    if isinstance(node, ast.BoolOp):
        *init, out = [nested(expr(v, env)) for v in node.values]
        for part in reversed(init):
            if isinstance(node.op, ast.And):
                out = f"if {part} then {nested(out)} else {FALSE}"
            else:
                out = f"if {part} then {TRUE} else {nested(out)}"
        return out
    if isinstance(node, ast.Compare):
        op, parts = node.ops[0], [node.left, *node.comparators]
    else:
        op, parts = node.op, [node.left, node.right]
    return call(OPS[type(op)], *(expr(p, env) for p in parts))


class Kernel:
    def __init__(self, index, task):
        self.name = f"q{index}"
        self.numeric = task in NUMERIC
        self.nodes = body(task)
        self.serial = 0

    def fresh(self, base):
        self.serial += 1
        return f"{base}{self.serial}"

    def block(self, nodes, env, end, parent):
        """The lets and final value of statements that continue with `end`."""
        lets, env = [], dict(env)
        for k, st in enumerate(nodes):
            rest = nodes[k + 1 :]
            if isinstance(st, ast.Return):
                return lets, parent(expr(st.value, env), env)
            if isinstance(st, ast.While):
                key, early = self.loop(st, rest, env, end, lets)
                if early:
                    later = chain(*self.block(rest, env, end, parent))
                    return lets, cond(f"{key}.done", parent(f"{key}.answer", env), later, True)
            elif isinstance(st, ast.If) and returns(st):
                test = expr(st.test, env)
                yes = chain(*self.block(st.body + rest, env, end, parent))
                no = chain(*self.block(st.orelse + rest, env, end, parent))
                return lets, cond(test, yes, no, True)
            elif isinstance(st, ast.If):
                self.join(st, rest, env, end, lets)
            else:
                self.assign(st, env, lets)
        return lets, end(env)

    def assign(self, st, env, lets):
        target = st.target if isinstance(st, ast.AugAssign) else st.targets[0]
        if ast.unparse(st) == "table = [0] * 257":
            lets += ["let vtable = @i64-alloc 257", ZERO]
            env["table"] = "vtable"
            return
        value = st.value
        if isinstance(st, ast.AugAssign):
            value = ast.BinOp(target, st.op, st.value)
        if isinstance(target, ast.Subscript):
            index = expr(target.slice, env)
            lets.append("let _ = " + call("@i64-set", env["table"], index, expr(value, env)))
            return
        lets.append(f"let v{target.id} = {expr(value, env)}")
        env[target.id] = f"v{target.id}"

    def join(self, st, rest, env, end, lets):
        """Bind an `if` without a `return` to the variables it changes."""
        outputs = sorted((writes([st]) - {"table"}) & live(rest, end.live))
        if not outputs and "table" not in writes([st]):
            raise ValueError(f"{self.name}: an if with no effect")

        def done(e):
            if len(outputs) == 1:
                return e.get(outputs[0], "0")
            return record((f"v{n}", e.get(n, "0")) for n in outputs) if outputs else "0"

        done.live = set(outputs)
        name = f"v{outputs[0]}" if len(outputs) == 1 else self.fresh("j") if outputs else "_"
        branches = []
        for nodes in (st.body, st.orelse):
            inner, value = self.block(nodes, env, done, None)
            # A branch that ends by binding its own result gives that value directly.
            last = f"let {name} = "
            if inner and inner[-1].startswith(last) and value == (name if outputs else "0"):
                inner, value = inner[:-1], inner[-1][len(last) :]
            branches.append(chain(inner, value))
        lets.append(f"let {name} = " + cond(expr(st.test, env), *branches, False))
        if len(outputs) == 1:
            env[outputs[0]] = name
        else:
            env.update({n: f"{name}.v{n}" for n in outputs})

    def loop(self, node, rest, env, end, lets):
        """Lower a `while` to `@loop` over the variables it changes."""
        state = sorted((writes(node.body) - {"table"}) & live([node], live(rest, end.live)))
        early = returns(node)
        if not state and not early:
            raise ValueError(f"{self.name}: a loop with no state")
        single = len(state) == 1 and not early
        key = f"v{state[0]}" if single else self.fresh("s")
        inner = dict(env)
        inner.update({n: key if single else f"{key}.v{n}" for n in state})

        def fields(e, done, answer):
            flags = [("done", done), ("answer", answer)] if early else []
            return record(flags + [(f"v{n}", e.get(n, "0")) for n in state])

        def again(e):
            if single:
                return call("@loop-step", e[state[0]])
            return "@loop-step " + fields(e, "0", "0")

        def leave(answer, e):
            return "@loop-exit " + fields(e, "1", answer)

        again.live = set(state)
        step = chain(*self.block(node.body, inner, again, leave))
        text = cond(expr(node.test, inner), step, f"@loop-exit {key}", True)
        init = env.get(state[0], "0") if single else fields(env, "0", "0")
        lets.append(f"let {key} = @loop {atom(init)} (lambda {key}.\n{indent(text)})")
        env.update({n: key if single else f"{key}.v{n}" for n in state})
        return key, early

    def effects(self):
        nodes = [n for st in self.nodes for n in ast.walk(st)]
        found = set()
        if any(isinstance(n, ast.List) for n in nodes):
            found |= {"Alloc", "Div", "Mut"}
        if any(isinstance(n, (ast.While, ast.FloorDiv, ast.Mod)) for n in nodes):
            found.add("Div")
        return " / {" + ", ".join(sorted(found)) + "}" if found else ""

    def render(self):
        def missing(_):
            raise ValueError(self.name)

        missing.live = set()
        arg = "n" if self.numeric else "s"
        text = chain(*self.block(self.nodes, {arg: f"v{arg}"}, missing, lambda v, _: v))
        if self.numeric:
            head = f"let {self.name} = lambda vn."
        else:
            head = f"let {self.name}: Buf -> Int -> Int{self.effects()} = lambda vs. lambda vlength."
        return f"{head}\n{indent(text)} in"


@cache
def kernels():
    return {task: Kernel(i, task).render() for i, task in enumerate(TASKS)}


DRIVER = """let input = @buf-alloc 1048576 in
let n = @stdin-slurp input 1048576 in
let arg = @buf-alloc 1048576 in
let out = @buf-alloc 32 in
let line = @scan-byte input 0 n 10 in
let k = @parse-i64 input 0 line in
let _ = @loop (@add line 1) (lambda start.
  if @lt start n then
    (let stop = @scan-byte input start (@sub n start) 10 in
     let len = @sub stop start in
     let _ = @buf-copy arg 0 input start len in
     let v = match k with
ARMS
       | _ => 0 in
     let w = @fmt-i64 out 0 v in
     let _ = @write 1 out w in
     let _ = @write 1 "\\n" 1 in
     @loop-step (@add stop 1))
  else @loop-exit start) in
0
"""


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        arg = "(@parse-i64 input start len)" if task in NUMERIC else "arg len"
        arms.append(f"       | {i} => q{i} {arg}")
    return DRIVER.replace("ARMS", "\n".join(arms))


def files():
    return {"suite.taca": "\n".join([*kernels().values(), driver()])}


def build(folder, tools):
    step([tools / TOOL, "compile", "suite.taca", "-o", "suite"], cwd=folder)
    return ["suite"]
