"""Faber: the shared trees as Faber functions over int, built natively with `faber build`.

Faber has `for ∞ while` loops, if/elif/else, early returns and mutable lists,
so each tree maps statement for statement. Text indexing counts Unicode
scalars and walks UTF-8 on every `s[i]` (warning W0039), so each string kernel
encodes its argument once into the documented byte buffer, `list<b8>`, and
reads `bytes[i] ↦ int`; a list's `length()` is O(1) and stays inline.
Faber has no compound assignment: `x += 1` and `x -= 1` are the postfix unit
steps `x ↑` and `x ↓` its docs recommend, and other updates are written out
as `x ← x op y`. A table is an empty `list<int>` given 257 zeros with
`append`, as Faber has no fill constructor. Integer `/` floors and `%` takes
the divisor's sign; the fixtures keep operands where these agree with C.
The emitted text is exactly what `faber format` leaves unchanged.

`faber build --release` compiles a native executable through Cranelift, the
documented ahead-of-time route; `faber run` is the in-memory JIT and reports
its engine on stderr. The driver parses numbers with `a ↦ int ⊥ 0`.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "Faber"
KEY = "faber"
NOTE = "Native release build through Cranelift. Each string kernel encodes its input once into a byte list."
VERSION = "1.38.0"
SOURCE = "https://github.com/faberlang/faber"
REVISION = "61830948ef4bd4a1f4eeba7f46967ba541a553bf"
LICENSE = "MIT OR Apache-2.0"
TOOL = "bin/faber"
DIGEST = "dc9362cc0aa89875fae1ebc72e492e2cc274a74a7fe22076140a198454786b2b"
ARTIFACT = "suite"
LAUNCH = ["./suite"]
RUN_ENV = {}

INDENT = "    "
OPS = {
    ast.Add: "+",
    ast.Sub: "-",
    ast.Mult: "*",
    ast.FloorDiv: "/",
    ast.Mod: "%",
    ast.Eq: "≡",
    ast.NotEq: "≢",
    ast.Lt: "≺",
    ast.LtE: "≼",
    ast.Gt: "≻",
    ast.GtE: "≽",
    ast.And: "and",
    ast.Or: "or",
}
# Binding strength from the expression chain in grammar/sources/source.fg.
LEVEL = {
    ast.Or: 1,
    ast.And: 2,
    ast.Eq: 3,
    ast.NotEq: 3,
    ast.Lt: 4,
    ast.LtE: 4,
    ast.Gt: 4,
    ast.GtE: 4,
    ast.Add: 5,
    ast.Sub: 5,
    ast.Mult: 6,
    ast.FloorDiv: 6,
    ast.Mod: 6,
}
UNARY = 7
STEP = {ast.Add: "↑", ast.Sub: "↓"}


def level(node):
    if isinstance(node, ast.UnaryOp):
        return UNARY
    if isinstance(node, ast.BoolOp | ast.BinOp):
        return LEVEL[type(node.op)]
    if isinstance(node, ast.Compare):
        return LEVEL[type(node.ops[0])]
    return UNARY + 1


def grouped(node, parent, tight):
    """Parenthesize where precedence would regroup, and where `faber format` adds clarity."""
    mine, outer = level(node), level(parent)
    if isinstance(node, ast.Subscript) and node.value.id == "s":
        # A conversion ends an expression, so arithmetic cannot follow it.
        return isinstance(parent, ast.BinOp | ast.UnaryOp)
    if mine < outer or tight and mine == outer:
        return True
    if isinstance(parent, ast.BoolOp):
        return isinstance(parent.op, ast.Or) and mine == LEVEL[ast.And]
    remainder = [isinstance(n.op, ast.Mod) for n in (node, parent) if isinstance(n, ast.BinOp)]
    return mine == outer == LEVEL[ast.Mod] and remainder.count(True) == 1


class Kernel:
    def __init__(self, task):
        self.nodes = body(task)
        self.numeric = task in NUMERIC
        stores = [
            n.id
            for n in ast.walk(ast.Module(self.nodes, []))
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
        ]
        self.mutable = {n for n in stores if stores.count(n) > 1}
        self.declared = set()
        self.lines = []

    def operand(self, node, parent, tight):
        text = self.expr(node)
        return f"({text})" if grouped(node, parent, tight) else text

    def expr(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            return "v" + node.id
        if isinstance(node, ast.Call) and ast.unparse(node) == "len(s)":
            return "bytes.length()"
        if isinstance(node, ast.Subscript):
            index = self.expr(node.slice)
            if node.value.id == "s":
                return f"bytes[{index}] ↦ int"
            return f"vtable[{index}]"
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return "-" + self.operand(node.operand, node, False)
        if isinstance(node, ast.BoolOp):
            op = f" {OPS[type(node.op)]} "
            return op.join(self.operand(v, node, True) for v in node.values)
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left, op, right = node.left, node.ops[0], node.comparators[0]
        elif isinstance(node, ast.BinOp):
            left, op, right = node.left, node.op, node.right
        else:
            raise ValueError(ast.dump(node))
        compare = isinstance(node, ast.Compare)
        return (
            f"{self.operand(left, node, compare)} {OPS[type(op)]} "
            f"{self.operand(right, node, True)}"
        )

    def put(self, depth, line):
        self.lines.append(INDENT * depth + line)

    def assign(self, depth, target, value):
        if isinstance(target, ast.Subscript):
            return self.put(depth, f"{self.expr(target)} ← {value}")
        name = self.expr(target)
        if target.id in self.declared:
            return self.put(depth, f"{name} ← {value}")
        self.declared.add(target.id)
        keyword = "mut" if target.id in self.mutable else "let"
        self.put(depth, f"{keyword} int {name} ← {value}")

    def update(self, depth, node):
        unit = isinstance(node.value, ast.Constant) and node.value.value == 1
        if unit and isinstance(node.target, ast.Name) and type(node.op) in STEP:
            return self.put(depth, f"{self.expr(node.target)} {STEP[type(node.op)]}")
        value = ast.BinOp(node.target, node.op, node.value)
        self.assign(depth, node.target, self.expr(value))

    def tail(self, depth, rest):
        while len(rest) == 1 and isinstance(rest[0], ast.If):
            self.put(depth, "}")
            self.put(depth, f"elif {self.expr(rest[0].test)} {{")
            self.block(depth + 1, rest[0].body)
            rest = rest[0].orelse
        if rest:
            self.put(depth, "}")
            self.put(depth, "else {")
            self.block(depth + 1, rest)
        self.put(depth, "}")

    def block(self, depth, nodes):
        for node in nodes:
            if isinstance(node, ast.Return):
                self.put(depth, f"return {self.expr(node.value)}")
            elif isinstance(node, ast.While):
                self.put(depth, f"for ∞ while {self.expr(node.test)} {{")
                self.block(depth + 1, node.body)
                self.put(depth, "}")
            elif isinstance(node, ast.If):
                self.put(depth, f"if {self.expr(node.test)} {{")
                self.block(depth + 1, node.body)
                self.tail(depth, node.orelse)
            elif isinstance(node, ast.AugAssign):
                self.update(depth, node)
            elif ast.unparse(node) == "table = [0] * 257":
                self.put(depth, "mut list<int> vtable ← empty")
                self.put(depth, "for exclusive 257 {")
                self.put(depth + 1, "vtable.append(0)")
                self.put(depth, "}")
            elif isinstance(node, ast.Assign) and len(node.targets) == 1:
                self.assign(depth, node.targets[0], self.expr(node.value))
            else:
                raise ValueError(ast.dump(node))

    def render(self, index):
        arg = "int vn" if self.numeric else "string vs"
        self.put(0, f"fn q{index}({arg}) → int {{")
        if not self.numeric:
            self.put(1, "let list<b8> bytes ← vs ↦ list<b8>")
        self.block(1, self.nodes)
        self.put(0, "}")
        return "\n".join(self.lines)


@cache
def kernels():
    return {task: Kernel(task).render(i) for i, task in enumerate(TASKS)}


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        arg = "a ↦ int ⊥ 0" if task in NUMERIC else "a"
        arms.append(f"            case {i} {{\n                r ← q{i}({arg})\n            }}")
    cases = "\n".join(arms)
    return f"""main args args {{
    let int k ← args[0] ↦ int ⊥ 0
    for range 1 ‥ args.length() let j {{
        let string a ← args[j]
        mut int r ← 0
        switch k {{
{cases}
        }}
        console.print("§"(r))
    }}
}}
"""


def files():
    return {"suite.fab": "\n\n".join(['import from "norma:console"', *kernels().values(), driver()])}


def build(folder, tools):
    step([tools / TOOL, "build", "--release", "suite.fab", "-o", "."], cwd=folder)
    return ["suite"]
