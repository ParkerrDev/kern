"""AILANG: the shared trees as pure AILANG functions, run on its bytecode VM.

AILANG has no loops and no mutation. Each while loop becomes a tail-recursive
helper `qKlN` whose parameters are the live loop variables (the lowering of
`functional.py`); it returns the variables the rest of the kernel reads, as a
tuple, plus an `Option[int]` when the loop body can return early. Every
assignment is a shadowing `let`, so tree names stay `vn`, `vs`, `vi`, `vtable`.
An `if` without a return yields the variables it changes; an `if` that
returns continues with the rest of the kernel in its other branch. The scratch
table is `A.make(257, 0)` and a write is the documented functional update
`A.set` (one copy per write). A string has no byte index and its `length`
counts code points, so a kernel binds `vs` once to the array of its UTF-8
bytes, whose `A.length` is O(1) and stays inline. `&&` and `||` short-circuit.
`ailang run` uses the reference tree evaluator by default; the guides name
`ailang run --bytecode` as the route for a program another process launches,
so the launch uses the VM. The minimal `ailang.toml` makes the build folder a
package: the launch names the file by absolute path, and outside a package
the module would then have to be called by that path (MOD010). The layout is
what `ailang fmt` prints, and the build checks that and that the VM compiles
every function.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from ..functional import live, writes
from . import step

NAME = "AILANG"
KEY = "ailang"
NOTE = "Runs on its bytecode VM, the route its guides name for programs another process launches. Each launch parses, checks and compiles the file."
VERSION = "1.0.2+898853d"
SOURCE = "https://github.com/sunholo-data/ailang"
REVISION = "898853dc94477a657b6712d80dd0add049f5ac16"
LICENSE = "Apache-2.0"
TOOL = "ailang"
DIGEST = "d87d85a1f5e0558181630cab23fdb278086807253877ea4d16e2042c0b67b8c4"
ARTIFACT = "suite.ail"
LAUNCH = ["{tools}/ailang", "run", "--caps", "IO,Env", "--bytecode", "suite.ail", "--"]
RUN_ENV = {}

INDENT = "  "
WIDTH = 120
OPS = {
    ast.Or: ("||", 2),
    ast.And: ("&&", 3),
    ast.Eq: ("==", 7),
    ast.NotEq: ("!=", 7),
    ast.Lt: ("<", 8),
    ast.LtE: ("<=", 8),
    ast.Gt: (">", 8),
    ast.GtE: (">=", 8),
    ast.Add: ("+", 12),
    ast.Sub: ("-", 12),
    ast.Mult: ("*", 13),
    ast.FloorDiv: ("/", 13),
    ast.Mod: ("%", 13),
}
PREFIX, ATOM = 14, 17


def indent(text):
    return "\n".join(INDENT + line if line else line for line in text.splitlines())


def braced(lets, value):
    """A block as `ailang fmt` prints it: `;` only before a value it could glue onto."""
    if not lets:
        return value
    lines = list(lets)
    if not (value[0].isalpha() or value[0] == "_"):
        lines[-1] += ";"
    return "{\n" + indent("\n".join([*lines, value])) + "\n}"


def joined(lets, value):
    """A branch that ends by binding its own value gives that value directly."""
    if lets and lets[-1].startswith(f"let {value} = "):
        return braced(lets[:-1], lets[-1][len(f"let {value} = ") :])
    return braced(lets, value)


def equation(head, value):
    """`head = value`, or the value on its own indented lines when its first line is too wide."""
    if len(f"{head} = {value}".split("\n")[0]) > WIDTH:
        return f"{head} =\n" + indent(value)
    return f"{head} = {value}"


def pattern(names):
    vs = [f"v{n}" for n in names]
    return vs[0] if len(vs) == 1 else "(" + ", ".join(vs) + ")"


def typ(name):
    return "Array[int]" if name in ("s", "table") else "int"


def returns(node):
    return any(isinstance(n, ast.Return) for n in ast.walk(node))


def level(node):
    if isinstance(node, ast.UnaryOp):
        return PREFIX
    if isinstance(node, ast.BoolOp | ast.BinOp):
        return OPS[type(node.op)][1]
    if isinstance(node, ast.Compare):
        return OPS[type(node.ops[0])][1]
    return ATOM


def expr(node):
    if isinstance(node, ast.Constant):
        return str(node.value)
    if isinstance(node, ast.Name):
        return "v" + node.id
    if isinstance(node, ast.Call):
        return f"A.length({expr(node.args[0])})"
    if isinstance(node, ast.Subscript):
        return f"A.get({expr(node.value)}, {expr(node.slice)})"
    if isinstance(node, ast.UnaryOp):
        inner = expr(node.operand)
        return "-" + (inner if level(node.operand) >= PREFIX else f"({inner})")
    if isinstance(node, ast.BoolOp):
        op, parts = node.op, node.values
    elif isinstance(node, ast.Compare):
        op, parts = node.ops[0], [node.left, *node.comparators]
    else:
        op, parts = node.op, [node.left, node.right]
    text, mine = OPS[type(op)]
    out = []
    for k, part in enumerate(parts):
        own = level(part)
        inner = expr(part)
        out.append(f"({inner})" if own < mine or k and own == mine else inner)
    return f" {text} ".join(out)


def assignment(st):
    """The `let` for one assignment statement."""
    target = st.target if isinstance(st, ast.AugAssign) else st.targets[0]
    if isinstance(st.value, ast.BinOp) and isinstance(st.value.left, ast.List):
        return "let vtable = A.make(257, 0)"
    value = st.value
    if isinstance(st, ast.AugAssign):
        value = ast.BinOp(target, st.op, st.value)
    if isinstance(target, ast.Subscript):
        return f"let vtable = A.set(vtable, {expr(target.slice)}, {expr(value)})"
    return f"let v{target.id} = {expr(value)}"


class Kernel:
    def __init__(self, index, task):
        self.name = f"q{index}"
        self.arg = "n" if task in NUMERIC else "s"
        self.nodes = body(task)
        self.helpers = []

    def block(self, nodes, scope, end, parent):
        """The lets and final value of statements that continue with `end`."""
        lets, scope = [], set(scope)
        for k, st in enumerate(nodes):
            rest = nodes[k + 1 :]
            if isinstance(st, ast.Return):
                return lets, parent(expr(st.value))
            if isinstance(st, ast.While):
                outputs, early, call = self.loop(st, rest, scope, end)
                if early:
                    return lets, self.early(call, outputs, rest, scope, end, parent)
                lets.append(f"let {pattern(outputs)} = {call}")
                scope |= set(outputs)
            elif isinstance(st, ast.If) and returns(st):
                test = expr(st.test)
                yes = braced(*self.block(st.body + rest, scope, end, parent))
                no = braced(*self.block(st.orelse + rest, scope, end, parent))
                return lets, f"if {test} then {yes} else {no}"
            elif isinstance(st, ast.If):
                outputs = sorted(writes([st]) & live(rest, end.live))

                def done(_, outputs=outputs):
                    return pattern(outputs)

                done.live = set(outputs)
                yes = joined(*self.block(st.body, scope, done, None))
                no = joined(*self.block(st.orelse, scope, done, None))
                lets.append(f"let {pattern(outputs)} = if {expr(st.test)} then {yes} else {no}")
                scope |= set(outputs)
            else:
                lets.append(assignment(st))
                scope |= writes([st])
        return lets, end(scope)

    def loop(self, node, rest, scope, end):
        key = f"{self.name}l{len(self.helpers) + 1}"
        self.helpers.append(None)
        slot = len(self.helpers) - 1
        outputs = sorted(writes(node.body) & live(rest, end.live))
        args = sorted(scope & live([node], outputs))
        early = returns(node)
        call = f"{key}({', '.join('v' + n for n in args)})"
        shape = [typ(n) for n in outputs]
        if early:
            shape.insert(0, "Option[int]")
        result = shape[0] if len(shape) == 1 else "(" + ", ".join(shape) + ")"

        def leave(answer):
            if answer:
                values = ["vtable" if n == "table" else "0" for n in outputs]
            else:
                values = [f"v{n}" if n in args else "0" for n in outputs]
            if early:
                values.insert(0, f"Some({answer})" if answer else "None")
            return values[0] if len(values) == 1 else "(" + ", ".join(values) + ")"

        def again(_):
            return call

        again.live = set(args)
        step = braced(*self.block(node.body, args, again, leave))
        params = ", ".join(f"v{n}: {typ(n)}" for n in args)
        head = f"pure func {key}({params}) -> {result}"
        self.helpers[slot] = equation(head, f"if {expr(node.test)} then {step} else {leave(None)}")
        return outputs, early, call

    def early(self, call, outputs, rest, scope, end, parent):
        """Continue after a loop that may have returned: `Some` carries the answer."""
        later = braced(*self.block(rest, scope | set(outputs), end, parent))
        if outputs:
            skip = ", ".join(["Some(answer)", *["_"] * len(outputs)])
            names = ", ".join(["None", *[f"v{n}" for n in outputs]])
            arms = [f"({skip}) => {parent('answer')},", f"({names}) => {later}"]
        else:
            arms = [f"Some(answer) => {parent('answer')},", f"None => {later}"]
        return f"match {call} {{\n" + indent("\n".join(arms)) + "\n}"

    def render(self):
        def missing(_):
            raise ValueError(self.name)

        missing.live = set()
        lets, value = self.block(self.nodes, {self.arg}, missing, lambda v: v)
        if self.arg == "s":
            lets.insert(0, "let vs = A.fromList(toInts(fromString(vs)))")
        param = "vn: int" if self.arg == "n" else "vs: string"
        head = f"pure func {self.name}({param}) -> int"
        main = f"{head} {braced(lets, value)}" if lets else equation(head, value)
        return "\n\n".join([*self.helpers, main])


@cache
def kernels():
    return {task: Kernel(i, task).render() for i, task in enumerate(TASKS)}


MANIFEST = """[package]
name = "matched/suite"
version = "0.1.0"
edition = "1"
"""

HEAD = """module suite
import std/array as A
import std/bytes (fromString, toInts)
import std/env (getArgs)
import std/string (stringToInt)"""

DRIVER = """pure func toInt(a: string) -> int = match stringToInt(a) {
  Some(n) => n,
  None => 0
}

pure func answer(k: int, a: string) -> int = match k {
ARMS
  _ => 0
}

func each(k: int, xs: [string]) -> () ! {IO} = match xs {
  [] => (),
  a :: rest => {
    println(show(answer(k, a)))
    each(k, rest)
  }
}

export func main() -> () ! {IO, Env} = match getArgs() {
  k :: rest => each(toInt(k), rest),
  [] => ()
}
"""


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        arg = "toInt(a)" if task in NUMERIC else "a"
        arms.append(f"  {i} => q{i}({arg}),")
    return DRIVER.replace("ARMS", "\n".join(arms))


def files():
    return {"ailang.toml": MANIFEST, "suite.ail": "\n\n".join([HEAD, *kernels().values(), driver()])}


def build(folder, tools):
    ailang = tools / TOOL
    step([ailang, "fmt", "--check", "suite.ail"], cwd=folder)
    step([ailang, "check", "--strict-bytecode", "suite.ail"], cwd=folder)
    return [str(ailang), "run", "--caps", "IO,Env", "--bytecode", "suite.ail", "--"]
