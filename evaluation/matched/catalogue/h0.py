"""H0: the shared trees as one-line Tape functions, built natively with `h0 build`.

Tape names nothing: a function's argument is register `a` and every tree
variable takes the lowest free register when it is first bound, as the
compiler does, so the shared `v` names cannot appear. A register first bound
inside a block ends with that block. Expressions are prefix (`+ab`), `+=`,
`-=` and `*=` are the compound statements `+bx`, `-bx` and `*bx`, and a
statement block is counted (`?x<TAB>N<TAB>M`, `Wx<TAB>N`). `and`/`or` are the
lazy `A`/`O`.

Values are u64 registers with wrapping `+ - *`; the tree's signed semantics
use H0's signed operations: `\\d` and `\\r` (truncating) for `//` and `%`, and
for ordering the native signed branch `?<\\Ia\\Ib`. That branch accepts only two
registers as the whole condition of `?` or `W`; every other ordering compare
(inside `A`/`O`, or on an expression) flips both sign bits with `^x\\m63` and
compares unsigned, which orders the same.

The table is `M2056`, 257 zeroed 8-byte slots per call, read with `\\B8` and
written with `\\Q8` at byte offset `*i8`. A string argument is a shared byte
view: `Bai` reads a byte and `Za` is its O(1) length, inlined. The driver reads
argv with std module q (`:a4`), parses numbers with std num (`:np`), dispatches
with one guarded call per task, as the C driver does, and prints through std
io (`:!`), adding the sign itself because `:!` writes unsigned decimal.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "H0"
KEY = "h0"
NOTE = "A static ELF with no libc, written straight from H0's register notation, so the shared variable names cannot appear."
VERSION = "0.1.1"
SOURCE = "https://github.com/h0lang/h0"
REVISION = "9b8afcba9cdad77f997fd457104fab378708ca37"
LICENSE = "Apache-2.0"
TOOL = "h0/build/h0-linux-x64"
DIGEST = "569a72b7a4f0b21627e65046e581712e4b5a2cd2e6a4436dec6679be99d64cae"
ARTIFACT = "suite"
LAUNCH = ["./suite"]
RUN_ENV = {}

ARITH = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.FloorDiv: "\\d", ast.Mod: "\\r"}
COMPOUND = {ast.Add, ast.Sub, ast.Mult}
EQUALITY = {ast.Eq: "E", ast.NotEq: "D"}
ORDER = {ast.Lt: "<", ast.Gt: ">", ast.LtE: "L", ast.GtE: "G"}
BOOL = {ast.And: "A", ast.Or: "O"}
REGISTERS = "abcdefghijklmnopqrstuvwxyz"


def join(parts):
    """Concatenate Tape pieces, with the TAB that keeps adjacent numbers apart."""
    out = ""
    for part in parts:
        if out and out[-1].isdigit() and part[0].isdigit():
            out += "\t"
        out += part
    return out


class Kernel:
    def __init__(self, task):
        self.nodes = body(task)
        self.numeric = task in NUMERIC
        self.live = {"n" if self.numeric else "s": "a"}
        self.scopes = [[]]

    def bind(self, name):
        reg = next(r for r in REGISTERS if r not in self.live.values())
        self.live[name] = reg
        self.scopes[-1].append(name)
        return reg

    def offset(self, index):
        if isinstance(index, ast.Constant):
            return str(8 * index.value)
        return join(["*", self.expr(index), "8"])

    def biased(self, node):
        return join(["^", self.expr(node), "\\m63"])

    def expr(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            return self.live[node.id]
        if isinstance(node, ast.Call) and ast.unparse(node) == "len(s)":
            return "Za"
        if isinstance(node, ast.Subscript):
            if node.value.id == "s":
                return join(["Ba", self.expr(node.slice)])
            return join(["\\B8", self.live["table"], self.offset(node.slice)])
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return join(["N", self.expr(node.operand)])
        if isinstance(node, ast.BinOp):
            return join([ARITH[type(node.op)], self.expr(node.left), self.expr(node.right)])
        if isinstance(node, ast.BoolOp):
            out = self.expr(node.values[0])
            for value in node.values[1:]:
                out = join([BOOL[type(node.op)], out, self.expr(value)])
            return out
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            op, left, right = type(node.ops[0]), node.left, node.comparators[0]
            if op in EQUALITY:
                return join([EQUALITY[op], self.expr(left), self.expr(right)])
            return join([ORDER[op], self.biased(left), self.biased(right)])
        raise ValueError(ast.dump(node))

    def test(self, node):
        """A branch or loop condition: two registers compare with the native signed form."""
        if (
            isinstance(node, ast.Compare)
            and type(node.ops[0]) in ORDER
            and all(isinstance(n, ast.Name) for n in (node.left, node.comparators[0]))
        ):
            left, right = (self.live[n.id] for n in (node.left, node.comparators[0]))
            return f"{ORDER[type(node.ops[0])]}\\I{left}\\I{right}"
        return self.expr(node)

    def block(self, nodes, tail=False):
        self.scopes.append([])
        out = [self.statement(n, tail and k == len(nodes) - 1) for k, n in enumerate(nodes)]
        for name in self.scopes.pop():
            del self.live[name]
        return out

    def counted(self, head, *bodies):
        counts = [str(len(b)) for b in bodies if b]
        if counts == ["1"]:
            counts = []
        return " ".join([join([head, *(f"\t{c}" for c in counts)]), *bodies[0], *bodies[1]])

    def statement(self, node, tail=False):
        if isinstance(node, ast.Return):
            return self.expr(node.value) if tail else join([".", self.expr(node.value)])
        if isinstance(node, ast.While):
            return self.counted(join(["W", self.test(node.test)]), self.block(node.body), [])
        if isinstance(node, ast.If):
            head = join(["?", self.test(node.test)])
            return self.counted(head, self.block(node.body), self.block(node.orelse))
        if isinstance(node, ast.AugAssign):
            reg, op = self.live[node.target.id], type(node.op)
            if op in COMPOUND:
                return join([ARITH[op], reg, self.expr(node.value)])
            return join([reg, ARITH[op], reg, self.expr(node.value)])
        target, value = node.targets[0], node.value
        if isinstance(target, ast.Subscript):
            reg = self.live["table"]
            return join(["\\Q8", reg, self.offset(target.slice), self.expr(value)])
        if ast.unparse(node) == "table = [0] * 257":
            return join([self.bind("table"), "M2056"])
        text = self.expr(value)
        reg = self.live.get(target.id) or self.bind(target.id)
        return join([reg, text])

    def render(self, index):
        head = f"1q{index}" + ("" if self.numeric else "'a")
        lines = [self.statement(n, k == len(self.nodes) - 1) for k, n in enumerate(self.nodes)]
        return " ".join([head, *lines])


@cache
def kernels():
    return {task: Kernel(task).render(i) for i, task in enumerate(TASKS)}


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        if task in NUMERIC:
            arms.append(f"?Ed{i}\t2 f:np\tVa0cb Y:put\t:q{i}\tf")
        else:
            arms.append(f"?Ed{i} Y:put\t:q{i}\tVa0c")
    loop = " ".join([f"W1\t{len(arms) + 3} c:a4\tea ?Ec-수\t1 '", *arms, "+e1"])
    return "\n".join(
        [
            ">+15q",
            f"0 aM131072 bM1 c:a4\t1a d:np\tVa0cb e2 {loop} Y:fl 0",
            '1put b0 ?<\\Ia\\Ib\t2 Y:!\t\\b"-" aNa Y:!\ta :!\t\\b"\\n"',
        ]
    )


def files():
    return {"suite.h0": "\n".join([driver(), *kernels().values()]) + "\n"}


def build(folder, tools):
    step([tools / "h0/h0", "build", "suite.h0", "-o", "suite"], cwd=folder)
    return ["suite"]
