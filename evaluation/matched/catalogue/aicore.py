"""AICore: the shared kernels as AICore functions, built natively with aic --release.

Loops, branches and early returns map one to one. AICore's && and || evaluate
both operands, so an `and`/`or` whose right operand could fault (index,
division, remainder or call) becomes an if expression; the rest stay && and
||. The scratch table is a Vec[Int] of 257 zeros written with place
assignment (`v[i] = x`), the documented element update. Kernels read the
input as Bytes: `vs[i]` is a bounds-checked UInt8 and its length is O(1).
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "AICore"
KEY = "aicore"
NOTE = "Native release build through LLVM. Its && and || evaluate both sides, so 27 conditions that could fault become if expressions. Int traps on overflow."
VERSION = "0.1.0"
SOURCE = "https://github.com/keaz/aicore"
REVISION = "fe402f44bd1ea27e20db94e2dc8a81c09c3e4b49"
LICENSE = "MIT OR Apache-2.0"
TOOL = "aic"
DIGEST = "9ad4cf2b57a81286ef815191af98bc9aedd4c6899eb87df6d0485b08f949cdb6"
ARTIFACT = "suite"
LAUNCH = ["./suite"]
RUN_ENV = {}

OPS = {
    ast.Add: "+",
    ast.Sub: "-",
    ast.Mult: "*",
    ast.FloorDiv: "/",
    ast.Mod: "%",
    ast.Eq: "==",
    ast.NotEq: "!=",
    ast.Lt: "<",
    ast.Gt: ">",
    ast.LtE: "<=",
    ast.GtE: ">=",
    ast.And: "&&",
    ast.Or: "||",
}
# Binding strength from the AICore grammar, lowest first.
LEVEL = {
    ast.Or: 1,
    ast.And: 2,
    ast.Eq: 3,
    ast.NotEq: 3,
    ast.Lt: 4,
    ast.Gt: 4,
    ast.LtE: 4,
    ast.GtE: 4,
    ast.Add: 5,
    ast.Sub: 5,
    ast.Mult: 6,
    ast.FloorDiv: 6,
    ast.Mod: 6,
}
CAST, PREFIX, ATOM = 7, 8, 9


def byte(index):
    return f"vs[{index}] as Int"


def faults(e):
    """True when evaluating e could panic: an index, a division, a remainder or a call."""
    for n in ast.walk(e):
        if isinstance(n, (ast.Subscript, ast.Call)):
            return True
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.FloorDiv, ast.Mod)):
            return True
    return False


def level(e):
    if isinstance(e, ast.BoolOp):
        # The if-expression form is a whole operand.
        return ATOM if faults(e.values[-1]) else LEVEL[type(e.op)]
    if isinstance(e, ast.Compare):
        return LEVEL[type(e.ops[0])]
    if isinstance(e, ast.BinOp):
        return LEVEL[type(e.op)]
    if isinstance(e, ast.UnaryOp):
        return PREFIX
    if isinstance(e, ast.Subscript) and e.value.id == "s":
        return CAST
    return ATOM


def pad(depth):
    return "    " * depth


def arm(text, depth):
    return "{\n" + pad(depth + 1) + text + "\n" + pad(depth) + "}"


class Kernel:
    def __init__(self, task):
        self.lines = []
        self.declared = set()
        stores = [
            n.id
            for n in ast.walk(ast.Module(body=body(task), type_ignores=[]))
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
        ]
        self.mutated = {n for n in stores if stores.count(n) > 1}

    def operand(self, e, floor, depth=0):
        text = self.expr(e, depth)
        return f"({text})" if level(e) < floor else text

    def logic(self, e, depth):
        """Fold `a && b && c` left to right, as AICore groups it.

        AICore's && and || evaluate both operands. Where the right operand
        could fault (an index, a division, a remainder or a call), the
        operator becomes an if expression to keep the short circuit.
        """
        op = LEVEL[type(e.op)]
        text = self.operand(e.values[0], op, depth)
        for value in e.values[1:]:
            if not faults(value):
                text += f" {OPS[type(e.op)]} {self.operand(value, op + 1, depth)}"
                continue
            right = arm(self.expr(value, depth + 1), depth)
            if isinstance(e.op, ast.And):
                text = f"if {text} {right} else {arm('false', depth)}"
            else:
                text = f"if {text} {arm('true', depth)} else {right}"
        return text

    def expr(self, e, depth):
        if isinstance(e, ast.Constant):
            return str(e.value)
        if isinstance(e, ast.Name):
            return "v" + e.id
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.USub):
            return "-" + self.operand(e.operand, PREFIX)
        if isinstance(e, ast.Call) and ast.unparse(e) == "len(s)":
            return "bytes.byte_len(vs)"
        if isinstance(e, ast.Subscript):
            i = self.expr(e.slice, 0)
            return byte(i) if e.value.id == "s" else f"vtable[{i}]"
        if isinstance(e, ast.BoolOp):
            return self.logic(e, depth)
        if isinstance(e, ast.Compare) and len(e.ops) == 1:
            op, left, right = e.ops[0], e.left, e.comparators[0]
        elif isinstance(e, ast.BinOp):
            op, left, right = e.op, e.left, e.right
        else:
            raise ValueError(ast.dump(e))
        x = self.operand(left, LEVEL[type(op)])
        if isinstance(op, ast.Lt) and x.endswith(" as Int"):
            # Rule L2 of the grammar: `as Int <` would open type arguments.
            x = f"({x})"
        return f"{x} {OPS[type(op)]} {self.operand(right, LEVEL[type(op)] + 1)}"

    def write(self, depth, line):
        self.lines.append(pad(depth) + line)

    def assign(self, target, value, depth):
        if isinstance(target, ast.Name) and target.id == "table":
            if ast.unparse(value) != "[0] * 257":
                raise ValueError(ast.unparse(value))
            self.declared.add("table")
            return self.write(depth, "let mut vtable = zeros(257);")
        place = self.expr(target, depth)
        text = self.expr(value, depth)
        if isinstance(target, ast.Name) and target.id not in self.declared:
            self.declared.add(target.id)
            mut = "mut " if target.id in self.mutated else ""
            return self.write(depth, f"let {mut}{place} = {text};")
        self.write(depth, f"{place} = {text};")

    def branch(self, e, depth, head):
        self.write(depth, f"{head}if {self.expr(e.test, depth)} {{")
        self.block(e.body, depth + 1)
        if len(e.orelse) == 1 and isinstance(e.orelse[0], ast.If):
            return self.branch(e.orelse[0], depth, "} else ")
        if e.orelse:
            self.write(depth, "} else {")
            self.block(e.orelse, depth + 1)
        self.write(depth, "}")

    def block(self, nodes, depth):
        for k, e in enumerate(nodes):
            if isinstance(e, ast.Return):
                self.write(depth, f"return {self.expr(e.value, depth)};")
            elif isinstance(e, ast.Assign):
                self.assign(e.targets[0], e.value, depth)
            elif isinstance(e, ast.AugAssign):
                # Written out as `x = x op y`, like the shared emitters.
                self.assign(e.target, ast.BinOp(e.target, e.op, e.value), depth)
            elif isinstance(e, ast.While):
                self.write(depth, f"while {self.expr(e.test, depth)} {{")
                self.block(e.body, depth + 1)
                self.write(depth, "}")
            elif isinstance(e, ast.If):
                self.branch(e, depth, "")
            else:
                raise ValueError(ast.dump(e))
            if isinstance(e, (ast.While, ast.If)) and k + 1 < len(nodes):
                # aic fmt ends a block-like statement with `;` unless it is the tail.
                self.lines[-1] += ";"

    def render(self, index, task):
        arg = "vn: Int" if task in NUMERIC else "vs: Bytes"
        self.block(body(task), 1)
        return "\n".join([f"fn q{index}({arg}) -> Int {{", *self.lines, "}"])


@cache
def kernels():
    return {t: Kernel(t).render(i, t) for i, t in enumerate(TASKS)}


HEAD = """module suite;

import std.bytes;
import std.env;
import std.io;
import std.string;
import std.vec;

fn zeros(count: Int) -> Vec[Int] {
    let mut out: Vec[Int] = vec.new_vec_with_capacity(count);
    let mut i = 0;
    while i < count {
        out = vec.push(out, 0);
        i += 1;
    };
    out
}
"""

MAIN = """fn main() -> Int effects { env, io } capabilities { env, io } {
    let k = string.parse_int(env.arg_at(1).unwrap_or("")).unwrap_or(0);
    let count = env.arg_count();
    let mut i = 2;
    while i < count {
        println_int(run(k, env.arg_at(i).unwrap_or("")));
        i += 1;
    };
    0
}
"""


def dispatch():
    arms = []
    for i, task in enumerate(TASKS):
        arg = "string.parse_int(a).unwrap_or(0)" if task in NUMERIC else "bytes.from_string(a)"
        arms.append(f"        {i} => q{i}({arg}),")
    arms.append("        _ => -1,")
    return "fn run(k: Int, a: String) -> Int {\n    match k {\n" + "\n".join(arms) + "\n    }\n}\n"


def files():
    parts = [HEAD, *(k + "\n" for k in kernels().values()), dispatch(), MAIN]
    return {"suite.aic": "\n".join(parts)}


def build(folder, tools):
    """Release build: aic picks O2 and links the runtime with clang."""
    step([tools / TOOL, "build", "suite.aic", "--release", "-o", "suite"], cwd=folder)
    return ["suite"]
