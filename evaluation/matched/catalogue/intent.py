"""Intent: the shared trees as Intent functions over Int, compiled to Rust and built with cargo.

Intent has while loops, if/else and early returns, so each tree maps statement
for statement. A String is codepoint-indexed: `s[i]` is a `Char` read with
`.to_codepoint()`, the documented route (ADR 0041). The Rust backend lowers
`len(s)` to `chars().count()`, which is O(n), so it is bound once as `vlength`.
The scratch table is an `Array<Int>` filled by pushing 257 zeros, as Intent
has no fill constructor. Augmented assignments are spelled out, as Intent has
none. Lines follow `intentc fmt`. There is no string-to-Int builtin, so the
driver parses digits with `to_codepoint() - 48`, as the self-hosted compiler
does, and dispatches k with an if/else chain (`match` takes no Int patterns).

`intentc build` emits Rust and runs `cargo build --release` in a temporary
crate. `build` runs the same two steps with the build folder as the crate, so
the target directory stays there and cargo runs offline.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "Intent"
KEY = "intent"
NOTE = "Compiles to Rust and builds with cargo's release profile, where i64 wraps."
VERSION = "dev-2061364"
SOURCE = "https://github.com/lhaig/intent"
REVISION = "206136483a92e70b6c8235434f9c49c71b07261a"
LICENSE = "Apache-2.0"
TOOL = "intentc"
DIGEST = "a799e08f6d7ca198b08d08cf114953ffe27c1ef4258afaa1b67e17334c13b256"
ARTIFACT = "suite"
LAUNCH = ["./suite"]
RUN_ENV = {}

INDENT = "    "
# Operators and precedence from internal/formatter/formatter.go.
OPS = {
    ast.Or: ("or", 2),
    ast.And: ("and", 3),
    ast.Eq: ("==", 5),
    ast.NotEq: ("!=", 5),
    ast.Lt: ("<", 6),
    ast.LtE: ("<=", 6),
    ast.Gt: (">", 6),
    ast.GtE: (">=", 6),
    ast.Add: ("+", 7),
    ast.Sub: ("-", 7),
    ast.Mult: ("*", 8),
    ast.FloorDiv: ("/", 8),
    ast.Mod: ("%", 8),
}
UNARY = 10
# The crate intentc writes (buildCargoToml in internal/compiler/compiler.go).
CARGO_TOML = '[package]\nname = "intent_output"\nversion = "0.1.0"\nedition = "2021"\n'


class Kernel:
    def __init__(self, task):
        self.nodes = body(task)
        self.numeric = task in NUMERIC
        tree = ast.Module(self.nodes, [])
        stores = [n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)]
        self.mutable = {n for n in stores if stores.count(n) > 1}
        self.length = any(isinstance(n, ast.Call) and ast.unparse(n) == "len(s)" for n in ast.walk(tree))
        self.declared = set()
        self.lines = []

    def infix(self, op, left, right, parent):
        """Print as the formatter does: parenthesize when weaker than the parent."""
        sign, prec = OPS[type(op)]
        text = f"{self.expr(left, prec)} {sign} {self.expr(right, prec + 1)}"
        return f"({text})" if prec < parent else text

    def expr(self, node, parent=0):
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            return "v" + node.id
        if isinstance(node, ast.Call) and ast.unparse(node) == "len(s)":
            return "vlength"
        if isinstance(node, ast.Subscript):
            index = self.expr(node.slice)
            if node.value.id == "s":
                return f"vs[{index}].to_codepoint()"
            return f"vtable[{index}]"
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return "-" + self.expr(node.operand, UNARY)
        if isinstance(node, ast.BoolOp):
            left = node.values[0]
            for right in node.values[1:-1]:
                left = ast.BoolOp(node.op, [left, right])
            return self.infix(node.op, left, node.values[-1], parent)
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            return self.infix(node.ops[0], node.left, node.comparators[0], parent)
        if isinstance(node, ast.BinOp):
            return self.infix(node.op, node.left, node.right, parent)
        raise ValueError(ast.dump(node))

    def put(self, depth, line):
        self.lines.append(INDENT * depth + line)

    def assign(self, depth, target, value):
        name = self.expr(target)
        if isinstance(target, ast.Subscript) or target.id in self.declared:
            return self.put(depth, f"{name} = {value};")
        self.declared.add(target.id)
        keyword = "let mutable" if target.id in self.mutable else "let"
        self.put(depth, f"{keyword} {name}: Int = {value};")

    def tail(self, depth, rest):
        while len(rest) == 1 and isinstance(rest[0], ast.If):
            self.put(depth, f"}} else if {self.expr(rest[0].test)} {{")
            self.block(depth + 1, rest[0].body)
            rest = rest[0].orelse
        if rest:
            self.put(depth, "} else {")
            self.block(depth + 1, rest)
        self.put(depth, "}")

    def block(self, depth, nodes):
        for node in nodes:
            if isinstance(node, ast.Return):
                self.put(depth, f"return {self.expr(node.value)};")
            elif isinstance(node, ast.While):
                self.put(depth, f"while {self.expr(node.test)} {{")
                self.block(depth + 1, node.body)
                self.put(depth, "}")
            elif isinstance(node, ast.If):
                self.put(depth, f"if {self.expr(node.test)} {{")
                self.block(depth + 1, node.body)
                self.tail(depth, node.orelse)
            elif isinstance(node, ast.AugAssign):
                value = ast.BinOp(node.target, node.op, node.value)
                self.assign(depth, node.target, self.expr(value))
            elif ast.unparse(node) == "table = [0] * 257":
                self.put(depth, "let mutable vtable: Array<Int> = [];")
                self.put(depth, "for slot in 0..257 {")
                self.put(depth + 1, "vtable.push(0);")
                self.put(depth, "}")
            elif isinstance(node, ast.Assign) and len(node.targets) == 1:
                self.assign(depth, node.targets[0], self.expr(node.value))
            else:
                raise ValueError(ast.dump(node))

    def render(self, index):
        arg = "vn: Int" if self.numeric else "vs: String"
        self.put(0, f"function q{index}({arg}) returns Int {{")
        if self.length:
            self.put(1, "let vlength: Int = len(vs);")
        self.block(1, self.nodes)
        self.put(0, "}")
        return "\n".join(self.lines)


@cache
def kernels():
    return {task: Kernel(task).render(i) for i, task in enumerate(TASKS)}


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        arg = "number(a)" if task in NUMERIC else "a"
        arms.append(f"if k == {i} {{\n            print(q{i}({arg}));\n        }}")
    chain = " else ".join(arms)
    return f"""function number(text: String) returns Int {{
    let mutable n: Int = 0;
    let mutable i: Int = 0;
    while i < len(text) {{
        n = n * 10 + (text[i].to_codepoint() - 48);
        i = i + 1;
    }}
    return n;
}}

entry function main() returns Int {{
    let argv: Array<String> = args();
    let k: Int = number(argv[1]);
    let mutable i: Int = 2;
    while i < len(argv) {{
        let a: String = argv[i];
        {chain}
        i = i + 1;
    }}
    return 0;
}}

"""


def files():
    return {"suite.intent": "\n\n".join(['module suite version "1.0";', *kernels().values(), driver()])}


def build(folder, tools):
    step([tools / TOOL, "build", "--emit", "suite.intent"], cwd=folder)
    (folder / "Cargo.toml").write_text(CARGO_TOML)
    (folder / "src").mkdir(exist_ok=True)
    (folder / "suite.rs").replace(folder / "src" / "main.rs")
    env = {"CARGO_TARGET_DIR": str(folder / "target")}
    step(["cargo", "build", "--release", "--offline"], cwd=folder, env=env)
    (folder / "target" / "release" / "intent_output").replace(folder / "suite")
    return ["suite"]
