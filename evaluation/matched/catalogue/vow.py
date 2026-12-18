"""Vow: emit the shared programs as one Vow module and build it with `vow build`.

Kernels follow the canonical printer of vow-syntax (4-space indent, minimal
parentheses, no compound assignment, nested `if` for `else if`), except that
`Vec::new()` keeps the call parentheses the printer drops, as the docs and
examples write it. Strings stay
`String`: `len()` is O(1), so it is inlined, and bytes are read with `byte_at`,
whose index is `u64`. The scratch table is a `Vec<i64>` filled by pushing 257
zeros, the documented idiom (vec_fill.vow). The default build verifies with
ESBMC (pinned 8.5 prebuilt in the tools folder) and compiles in release mode.
`print_i64` flushes on every call, so the driver collects the answers in one
String and prints it once.
"""

import ast
from functools import cache
import json
import os

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "Vow"
KEY = "vow"
NOTE = "Native build through Cranelift with default verification. The trees carry no contracts, so the binary matches an unverified build."
VERSION = "0.11.0"
SOURCE = "https://github.com/vow-lang/vow"
REVISION = "a9f4a90822bdb2d1cda266eb0ef91037b42e6d25"
LICENSE = "MIT"
TOOL = "bin/vow"
DIGEST = "f7f6f77eee4814605a61ee585017b96e272a9773bd173f84dfc313572dc9dba9"
ARTIFACT = "suite"
LAUNCH = ["./suite"]
RUN_ENV = {}
ESBMC = "esbmc/release/bin"
ESBMC_VERSION = "ESBMC version 8.5.0 64-bit x86_64 linux"

BINARY = {
    ast.Add: ("+", 8),
    ast.Sub: ("-", 8),
    ast.Mult: ("*", 9),
    ast.FloorDiv: ("/", 9),
    ast.Mod: ("%", 9),
    ast.Eq: ("==", 3),
    ast.NotEq: ("!=", 3),
    ast.Lt: ("<", 3),
    ast.LtE: ("<=", 3),
    ast.Gt: (">", 3),
    ast.GtE: (">=", 3),
    ast.And: ("&&", 2),
    ast.Or: ("||", 1),
}
ATOM = 255
CAST = 254


def infix(op, left, right):
    """Join two operands with the printer's rule: equal precedence groups to the left."""
    sign, prec = BINARY[op]
    a = left[0] if left[1] >= prec else f"({left[0]})"
    b = right[0] if right[1] > prec else f"({right[0]})"
    return f"{a} {sign} {b}", prec


def index(node, text):
    """A u64 index: literals coerce, anything else is cast."""
    if isinstance(node, ast.Constant):
        return text
    inner = text if isinstance(node, (ast.Name, ast.Call, ast.Subscript)) else f"({text})"
    return f"{inner} as u64"


class Kernel:
    def __init__(self, task):
        self.task = task
        self.lines = []
        self.scopes = [{}]

    def expr(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value), ATOM
        if isinstance(node, ast.Name):
            return "v" + node.id, ATOM
        if isinstance(node, ast.Call):
            if ast.unparse(node) != "len(s)":
                raise ValueError(ast.dump(node))
            return "vs.len() as i64", CAST
        if isinstance(node, ast.Subscript):
            at = index(node.slice, self.expr(node.slice)[0])
            if node.value.id == "table":
                return f"vtable[{at}]", ATOM
            return f"vs.byte_at({at})", ATOM
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            text, prec = self.expr(node.operand)
            return ("-" + text if prec == ATOM else f"-({text})"), 10
        if isinstance(node, ast.BinOp):
            return infix(type(node.op), self.expr(node.left), self.expr(node.right))
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            return infix(type(node.ops[0]), self.expr(node.left), self.expr(node.comparators[0]))
        if isinstance(node, ast.BoolOp):
            out = self.expr(node.values[0])
            for value in node.values[1:]:
                out = infix(type(node.op), out, self.expr(value))
            return out
        raise ValueError(ast.dump(node))

    def put(self, depth, text):
        self.lines.append(["    " * depth, text])

    def assign(self, depth, target, value):
        if isinstance(target, ast.Subscript):
            at = index(target.slice, self.expr(target.slice)[0])
            self.put(depth, f"vtable[{at}] = {value};")
            return
        name = "v" + target.id
        for scope in reversed(self.scopes):
            if name in scope:
                scope[name][1] = "let mut "
                self.put(depth, f"{name} = {value};")
                return
        line = ["    " * depth, "let ", f"{name}: i64 = {value};"]
        self.scopes[-1][name] = line
        self.lines.append(line)

    def table(self, depth):
        self.put(depth, "let vtable: Vec<i64> = Vec::new();")
        self.put(depth, "let mut w: u64 = 0;")
        self.put(depth, "while w < 257 {")
        self.put(depth + 1, "vtable.push(0);")
        self.put(depth + 1, "w = w + 1;")
        self.put(depth, "}")

    def nested(self, depth, statements):
        self.scopes.append({})
        self.block(depth + 1, statements, False)
        self.scopes.pop()

    def block(self, depth, statements, top):
        for i, st in enumerate(statements):
            if isinstance(st, ast.Return):
                value = self.expr(st.value)[0]
                tail = top and i == len(statements) - 1
                self.put(depth, value if tail else f"return {value};")
            elif isinstance(st, ast.Assign) and ast.unparse(st.targets[0]) == "table":
                self.table(depth)
            elif isinstance(st, ast.Assign):
                self.assign(depth, st.targets[0], self.expr(st.value)[0])
            elif isinstance(st, ast.AugAssign):
                value = infix(type(st.op), self.expr(st.target), self.expr(st.value))[0]
                self.assign(depth, st.target, value)
            elif isinstance(st, (ast.While, ast.If)):
                key = "while" if isinstance(st, ast.While) else "if"
                self.put(depth, f"{key} {self.expr(st.test)[0]} {{")
                self.nested(depth, st.body)
                if st.orelse:
                    self.put(depth, "} else {")
                    self.nested(depth, st.orelse)
                self.put(depth, "}")
            else:
                raise ValueError(ast.dump(st))

    def render(self):
        name = "q" + str(list(TASKS).index(self.task))
        param = "vn: i64" if self.task in NUMERIC else "vs: String"
        self.block(1, body(self.task), True)
        lines = ["".join(line) for line in self.lines]
        return "\n".join([f"fn {name}({param}) -> i64 {{", *lines, "}"])


@cache
def kernels():
    return {t: Kernel(t).render() for t in TASKS}


def dispatch():
    arms = []
    for i, t in enumerate(TASKS):
        arg = "a.parse_i64().unwrap()" if t in NUMERIC else "a"
        arms.append(f"    if k == {i} {{\n        return q{i}({arg});\n    }}")
    return "fn run(k: i64, a: String) -> i64 [panic] {\n" + "\n".join(arms) + "\n    0\n}"


MAIN = """fn main() -> i32 [io, panic, read] {
    let argv: Vec<String> = args();
    let k: i64 = argv[1].parse_i64().unwrap();
    let out: String = String::new();
    let mut i: u64 = 2;
    while i < argv.len() {
        let a: String = argv[i];
        out.push_str(int_to_string(run(k, a)));
        out.push_str("\\n");
        i = i + 1;
    }
    print_str(out);
    0
}"""


def files():
    parts = ["module Suite", *kernels().values(), dispatch(), MAIN]
    return {"suite.vow": "\n\n".join(parts) + "\n"}


def build(folder, tools):
    """The default `vow build`: ESBMC verification, then a release native build."""
    esbmc = tools / ESBMC
    found = step([esbmc / "esbmc", "--version"], cwd=folder).strip()
    if found != ESBMC_VERSION:
        raise ValueError(f"expected {ESBMC_VERSION}, found {found}")
    env = {
        "PATH": f"{esbmc}:{os.environ['PATH']}",
        "VOW_RUNTIME_PATH": str(tools / "bin/libvow_runtime.a"),
    }
    result = json.loads(step([tools / TOOL, "build", "suite.vow", "-o", ARTIFACT], cwd=folder, env=env))
    if result["status"] != "Verified":
        raise RuntimeError(f"vow build reported {result['status']}")
    return [ARTIFACT]
