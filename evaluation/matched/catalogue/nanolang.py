"""NanoLang: emit the shared programs as one NanoLang file and build it with nanoc.

Kernels follow the style of the official examples and the self-hosted compiler
(4-space indent, prefix operators, annotated `let`, `let mut` only for names
that are set again, `else` with a nested `if` rather than `else if`). Strings
are C strings: `str_length` scans, so it is bound once as `vlength`, and bytes
are read with `char_at`. The scratch table is `(array_new 257 0)`, mutated with
`array_set`; the array docs require `let mut` for that. `and`/`or` already
short-circuit. Kernels carry no shadow tests: the compiler only warns, and the
other entries carry no tests either. nanoc compiles the generated C without an
-O flag; its performance guide says to compile generated C with -O2 or -O3 and
compares with C at -O2, so the build sets NANO_CFLAGS=-O2, the documented way
to pass flags.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "NanoLang"
KEY = "nanolang"
NOTE = "Compiles to C at -O2, the level NanoLang's performance guide recommends, set through NANO_CFLAGS."
VERSION = "5.1.0"
SOURCE = "https://github.com/jordanhubbard/nanolang"
REVISION = "3f036c2f61bed457e939874ca584982aa602e441"
LICENSE = "Apache-2.0"
TOOL = "bin/nanoc"
DIGEST = "15bc46467bd846c3d9193f7973da1d59a72ab760c700919c17af0ff42716d865"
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
    ast.LtE: "<=",
    ast.Gt: ">",
    ast.GtE: ">=",
    ast.And: "and",
    ast.Or: "or",
}


class Kernel:
    def __init__(self, task):
        self.task = task
        self.lines = []
        self.scopes = [{}]

    def expr(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            return "v" + node.id
        if isinstance(node, ast.Call):
            if ast.unparse(node) != "len(s)":
                raise ValueError(ast.dump(node))
            return "vlength"
        if isinstance(node, ast.Subscript):
            at = self.expr(node.slice)
            if node.value.id == "table":
                return f"(at vtable {at})"
            return f"(char_at vs {at})"
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return "-" + self.expr(node.operand)
        if isinstance(node, ast.BinOp):
            return f"({OPS[type(node.op)]} {self.expr(node.left)} {self.expr(node.right)})"
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            return f"({OPS[type(node.ops[0])]} {self.expr(node.left)} {self.expr(node.comparators[0])})"
        if isinstance(node, ast.BoolOp):
            out = self.expr(node.values[-1])
            for value in reversed(node.values[:-1]):
                out = f"({OPS[type(node.op)]} {self.expr(value)} {out})"
            return out
        raise ValueError(ast.dump(node))

    def put(self, depth, text):
        self.lines.append(["    " * depth, text])

    def assign(self, depth, target, value):
        if isinstance(target, ast.Subscript):
            self.put(depth, f"(array_set vtable {self.expr(target.slice)} {value})")
            return
        name = "v" + target.id
        for scope in reversed(self.scopes):
            if name in scope:
                scope[name][1] = "let mut "
                self.put(depth, f"set {name} {value}")
                return
        line = ["    " * depth, "let ", f"{name}: int = {value}"]
        self.scopes[-1][name] = line
        self.lines.append(line)

    def nested(self, depth, statements):
        self.scopes.append({})
        self.block(depth + 1, statements)
        self.scopes.pop()

    def branch(self, depth, st):
        self.put(depth, f"if {self.expr(st.test)} {{")
        self.nested(depth, st.body)
        if st.orelse:
            self.put(depth, "} else {")
            self.nested(depth, st.orelse)
        self.put(depth, "}")

    def block(self, depth, statements):
        for st in statements:
            if isinstance(st, ast.Return):
                self.put(depth, f"return {self.expr(st.value)}")
            elif isinstance(st, ast.Assign) and ast.unparse(st.targets[0]) == "table":
                self.put(depth, "let mut vtable: array<int> = (array_new 257 0)")
            elif isinstance(st, ast.Assign):
                self.assign(depth, st.targets[0], self.expr(st.value))
            elif isinstance(st, ast.AugAssign):
                value = f"({OPS[type(st.op)]} {self.expr(st.target)} {self.expr(st.value)})"
                self.assign(depth, st.target, value)
            elif isinstance(st, ast.While):
                self.put(depth, f"while {self.expr(st.test)} {{")
                self.nested(depth, st.body)
                self.put(depth, "}")
            elif isinstance(st, ast.If):
                self.branch(depth, st)
            else:
                raise ValueError(ast.dump(st))

    def render(self):
        name = "q" + str(list(TASKS).index(self.task))
        if self.task in NUMERIC:
            param = "vn: int"
        else:
            param = "vs: string"
            self.put(1, "let vlength: int = (str_length vs)")
        self.block(1, body(self.task))
        lines = ["".join(line) for line in self.lines]
        return "\n".join([f"fn {name}({param}) -> int {{", *lines, "}"])


@cache
def kernels():
    return {t: Kernel(t).render() for t in TASKS}


def dispatch():
    arms = []
    for i, t in enumerate(TASKS):
        arg = "(string_to_int a)" if t in NUMERIC else "a"
        arms.append(f"    if (== k {i}) {{\n        return (q{i} {arg})\n    }}")
    return "fn run(k: int, a: string) -> int {\n" + "\n".join(arms) + "\n    return 0\n}"


MAIN = """fn main() -> int {
    let k: int = (string_to_int (env.argv 1))
    let mut i: int = 2
    while (< i (env.argc)) {
        (println (run k (env.argv i)))
        set i (+ i 1)
    }
    return 0
}"""


def files():
    parts = ['module "modules/std/env.nano" as env', *kernels().values(), dispatch(), MAIN]
    return {"suite.nano": "\n\n".join(parts) + "\n"}


def build(folder, tools):
    """nanoc runs the shadow tests, emits C and compiles it at the documented -O2."""
    env = {"NANO_MODULE_PATH": str(tools), "NANO_CFLAGS": "-O2"}
    step([tools / TOOL, "suite.nano", "-o", ARTIFACT], cwd=folder, env=env)
    return [ARTIFACT]
