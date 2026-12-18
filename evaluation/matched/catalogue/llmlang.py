"""LLMLang: the shared trees as llmlang functions, compiled to native code by llm-clang.

llmlang is prefix-arity: every operator and call takes a fixed number of
operands, so the trees need no parentheses. It has no loops and no mutable
locals, so the emitter writes each tree the way the spec's canonical recursive
loop is written (LLM_SPEC.md section 8). A `while` becomes a function `qNwK`
over the variables still needed, whose exit branch carries the rest of the
block, so every function returns the kernel's answer and an early `return` is
just that answer. Reassignment is a new `L` binding of the same `v` name. An
`if` without a `return` that changes one live variable is an `L` binding of a
`?` expression, one that changes none is `. ? ...` before the rest, and any
other `if` carries the rest of the block into both branches. The scratch
table is a one-field shape instance (`N Tab 257`, zeroed by the runtime) read
with `G` and written in place with `S`; it is borrowed by the helpers.

llmlang has no `and`/`or`: `&` and `|` on the 0/1 results of comparisons are
its idiom (its own tests write `& $ first_ok $ last_ok`) and evaluate both
sides, so an operand that indexes, divides or calls becomes `? a b 0` or
`? a 1 b` instead. There is no `!=`, `<=` or `>=`: a test on one is the
opposite comparison with the branches swapped, and a value is that comparison
under `? c 0 1`. There is no remainder operator (`%` is money):
`rem` is `a - a / b * b`, the idiom the triage notes give; `/` truncates and
i64 wraps, so both match C. The input string is `bytes`, whose `len` is O(1)
and stays inline; `at` reads byte i.

llmlang cannot read process arguments: no argc/argv reaches `main`. It reads
stdin a line at a time with `( 0` (null at end of input), so INPUT is stdin.
k and the numeric inputs are parsed by `I num int`, and a string input
becomes `bytes` with `from_str`. Each answer is written with `) 1` as soon as
it is known.

llm-clang is the documented driver: it compiles the program at LLVM O3 (the
only level) for the native CPU and links the C runtime and the Rust component
archive from the tools folder, which holds the compiler, llm-clang and the
runtime, lib and target folders of the same clone, prebuilt there once.
Its default hoisting of a costly left operand onto a worker thread (the
documented `--parallel 50` threshold) stays on; it forks in smoothing.
There is no formatter; the layout follows the repository's tests: four-space
bodies, `L` and `.` chains at one level, `?` branches four deeper, and the
dispatch as a flat `?` ladder.
"""

import ast
from functools import cache
import os

from ..cases import NUMERIC, TASKS
from ..emit import body
from ..functional import live, writes
from . import step

NAME = "LLMLang"
KEY = "llmlang"
NOTE = "Native build at O3 through LLVM. Reads its inputs on stdin, and its default runtime may move a costly operand onto a worker thread."
VERSION = "0.5.0"
SOURCE = "https://github.com/paulprogrammer/llmlang"
REVISION = "75222b0b2d5286dff5d3a60c2b921a0d7237624e"
LICENSE = "GPL-3.0 WITH AdditionRef-llmlang-runtime-exception"
TOOL = "llmlang"
DIGEST = "74fde75f91fe527eeb186b700aa0f4fe6cd19eff274c7a27ad6caeb4a3611cba"
ARTIFACT = "suite"
LAUNCH = ["./suite"]
RUN_ENV = {}
INPUT = "stdin"

INDENT = "    "
OPS = {
    ast.Add: "+",
    ast.Sub: "-",
    ast.Mult: "*",
    ast.FloorDiv: "/",
    ast.Eq: "=",
    ast.Lt: "lt",
    ast.Gt: "gt",
}
NEGATED = {ast.NotEq: "=", ast.LtE: "gt", ast.GtE: "lt"}
TYPES = {"s": "bytes", "table": "Tab"}

PRELUDE = """I num int
I bytes from_str
I bytes len
I bytes at

# Tab v

: rem a:int b:int
    - $ a * / $ a $ b $ b"""


def indent(lines):
    return [INDENT + line for line in lines]


def returns(node):
    return any(isinstance(n, ast.Return) for n in ast.walk(node))


def faults(node):
    """An operand that indexes, divides or calls must not run when C would skip it."""
    return any(
        isinstance(n, (ast.Subscript, ast.Call))
        or isinstance(n, ast.BinOp) and isinstance(n.op, (ast.FloorDiv, ast.Mod))
        for n in ast.walk(node)
    )


def conditional(head, yes, no):
    """`head` then two branches, on one line when both are."""
    if len(yes) == 1 and len(no) == 1:
        return [f"{head} {yes[0]} {no[0]}"]
    return [head, *indent(yes), *indent(no)]


def effect(lines):
    """A branch kept only for its effects: a lone `S` is its own value."""
    if len(lines) == 2 and lines[0].startswith(". ") and lines[1] == "0":
        return [lines[0][2:]]
    return lines


def settle(name, lines):
    """A branch that only binds its output yields the value itself."""
    if len(lines) == 2 and lines[0].startswith(f"L v{name} ") and lines[1] == f"$ v{name}":
        return [lines[0][len(name) + 4 :]]
    return lines


class Kernel:
    def __init__(self, task, index):
        self.nodes = body(task)
        self.name = f"q{index}"
        self.arg = "n" if task in NUMERIC else "s"
        self.helpers = []
        self.serial = 0

    def fresh(self, base):
        self.serial += 1
        return f"{base}{self.serial}"

    def expr(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            return "$ v" + node.id
        if isinstance(node, ast.Call):
            return "@1 len $ vs"
        if isinstance(node, ast.Subscript):
            if node.value.id == "s":
                return "@2 at $ vs " + self.expr(node.slice)
            return "G $ vtable v " + self.expr(node.slice)
        if isinstance(node, ast.UnaryOp):
            if isinstance(node.operand, ast.Constant):
                return f"-{node.operand.value}"
            return "- 0 " + self.expr(node.operand)
        if isinstance(node, ast.BoolOp):
            return self.boolean(node)
        if isinstance(node, ast.Compare):
            op, left, right = node.ops[0], node.left, node.comparators[0]
        else:
            op, left, right = node.op, node.left, node.right
        pair = self.expr(left) + " " + self.expr(right)
        if isinstance(op, ast.Mod):
            return "@2 rem " + pair
        if type(op) in NEGATED:
            return f"? {NEGATED[type(op)]} {pair} 0 1"
        return f"{OPS[type(op)]} {pair}"

    def boolean(self, node):
        """`and`/`or` left to right, short-circuit wherever the right side could fault."""
        both = isinstance(node.op, ast.And)
        text = self.expr(node.values[0])
        for value in node.values[1:]:
            right = self.expr(value)
            if not faults(value):
                text = f"{'&' if both else '|'} {text} {right}"
            elif both:
                text = f"? {text} {right} 0"
            else:
                text = f"? {text} 1 {right}"
        return text

    def assignment(self, st, env):
        """The binding line of one assignment and the names bound after it."""
        target = st.target if isinstance(st, ast.AugAssign) else st.targets[0]
        if isinstance(target, ast.Subscript):
            index, value = self.expr(target.slice), self.expr(st.value)
            return f". S $ vtable v {index} {value}", env
        if target.id == "table":
            return "L vtable N Tab 257", env | {"table"}
        value = st.value
        if isinstance(st, ast.AugAssign):
            value = ast.BinOp(target, st.op, value)
        return f"L v{target.id} {self.expr(value)}", env | {target.id}

    def block(self, statements, env, end):
        """Lines of a block yielding the kernel's answer, or `end` when it runs out."""
        if not statements:
            return end(env)
        st, *rest = statements
        if isinstance(st, ast.Return):
            return [self.expr(st.value)]
        if isinstance(st, ast.While):
            return self.loop(st, rest, env, end)
        if isinstance(st, ast.If):
            return self.branch(st, rest, env, end)
        line, env = self.assignment(st, env)
        return [line, *self.block(rest, env, end)]

    def choose(self, prefix, test, yes, no):
        """`?` on a test; a negated comparison tests its opposite with the branches swapped."""
        if isinstance(test, ast.Compare) and type(test.ops[0]) in NEGATED:
            pair = self.expr(test.left) + " " + self.expr(test.comparators[0])
            return conditional(f"{prefix}? {NEGATED[type(test.ops[0])]} {pair}", no, yes)
        return conditional(f"{prefix}? {self.expr(test)}", yes, no)

    def branch(self, st, rest, env, end):
        outputs = sorted(writes([st]) & live(rest, end.live) - {"table"})
        if returns(st) or len(outputs) > 1:
            yes = self.block(st.body + rest, env, end)
            no = self.block(st.orelse + rest, env, end)
            return self.choose("", st.test, yes, no)
        if not outputs:
            done = lambda _: ["0"]
            done.live = set()
            yes = effect(self.block(st.body, env, done))
            no = effect(self.block(st.orelse, env, done))
            return self.choose(". ", st.test, yes, no) + self.block(rest, env, end)
        (name,) = outputs

        def value(inner):
            return [f"$ v{name}" if name in inner else "0"]

        value.live = {name}
        yes = settle(name, self.block(st.body, env, value))
        no = settle(name, self.block(st.orelse, env, value))
        later = self.block(rest, env | {name}, end)
        return self.choose(f"L v{name} ", st.test, yes, no) + later

    def loop(self, node, rest, env, end):
        """A while loop as a recursive function whose exit branch runs the rest of the block."""
        key = self.fresh(self.name + "w")
        args = sorted(env & live([node, *rest], end.live))
        call = f"@{len(args)} {key} " + " ".join(f"$ v{a}" for a in args)

        def again(_):
            return [call]

        again.live = set(args)
        step = self.block(node.body, set(args), again)
        done = self.block(rest, set(args), end)
        code = self.choose("", node.test, step, done)
        signature = " ".join(f"v{a}:{TYPES.get(a, 'int')}" for a in args)
        self.helpers.append("\n".join([f": {key} {signature}", *indent(code)]))
        return [call]

    def render(self):
        def missing(_):
            raise ValueError(self.name)

        missing.live = set()
        lines = self.block(self.nodes, {self.arg}, missing)
        head = f": {self.name} v{self.arg}:{TYPES.get(self.arg, 'int')}"
        return "\n\n".join([*self.helpers, "\n".join([head, *indent(lines)])])


@cache
def kernels():
    return {task: Kernel(task, i).render() for i, task in enumerate(TASKS)}


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        parse = "int" if task in NUMERIC else "from_str"
        arms += [f"? = $ k {i}", f"{INDENT}@1 q{i} @1 {parse} $ a"]
    return "\n".join(
        [
            ": run k:int a:str",
            *indent(arms),
            INDENT + "0",
            "",
            ": each k:int",
            *indent(
                [
                    "L a ( 0",
                    "? $ a",
                    *indent([". ) 1 sc str @2 run $ k $ a \"\\n\"", "@1 each $ k", "0"]),
                ]
            ),
            "",
            ": main",
            INDENT + "@1 each @1 int ( 0",
        ]
    )


def files():
    return {"suite.llm": "\n\n".join([PRELUDE, *kernels().values(), driver()]) + "\n"}


def build(folder, tools):
    """llm-clang finds llmlang on PATH and the runtime beside itself."""
    env = {"PATH": f"{tools}{os.pathsep}{os.environ.get('PATH', '')}"}
    step([tools / "llm-clang", "suite.llm", "-o", ARTIFACT], cwd=folder, env=env)
    return [ARTIFACT]
