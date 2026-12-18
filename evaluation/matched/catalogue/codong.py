"""Codong: the shared trees as Codong functions, compiled to Go by `codong build`.

Codong has one number type, a float64, so every tree value is a float: `+ - *`
and comparisons are float operations, `%` is Go's `math.Mod` (C's truncating
sign rule), and `//` becomes `int(a / b)`, the documented `int()` conversion
truncating the float quotient (exact while operands stay below 2^53). Compound
assignment exists for `+= -= *=`; `//=` and `%=` are spelled out. A string has
no byte read: `s[i]` gives a one-character string and there is no `ord`, so a
global `codes` map built once with `chr()` turns it back into its code. `len`
is the O(1) `s.len()`, inlined. The scratch table is a fresh list from
`range(0, 257).map(...)`. `&&` and `||` short-circuit. `codong fmt` is not
implemented in this release, so the layout follows SPEC.md section 18 and the
official examples. The driver reads `args.all()` (the documented args module),
parses numbers with `int()` and dispatches with `match`.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "Codong"
KEY = "codong"
NOTE = "Compiles to Go. Every number is a float64, which stays exact here because no value passes 2^53."
VERSION = "0.1.3"
SOURCE = "https://github.com/brettinhere/Codong"
REVISION = "90cbbfc0f43d86dd68756e3bb9624a2d722ba521"
LICENSE = "MIT"
TOOL = "codong"
DIGEST = "fb23238ae94d5472ccc68711337342595f9cb50f7f1205d1975ae9dc0cc32a96"
ARTIFACT = "suite"
LAUNCH = ["./suite"]
RUN_ENV = {}
GO = "go@1.26.11"

# Operator and binding strength from SPEC.md section 16 (higher binds tighter).
OPS = {
    ast.Or: ("||", 1),
    ast.And: ("&&", 2),
    ast.Eq: ("==", 3),
    ast.NotEq: ("!=", 3),
    ast.Lt: ("<", 4),
    ast.LtE: ("<=", 4),
    ast.Gt: (">", 4),
    ast.GtE: (">=", 4),
    ast.Add: ("+", 5),
    ast.Sub: ("-", 5),
    ast.Mult: ("*", 6),
    ast.FloorDiv: ("/", 6),
    ast.Mod: ("%", 6),
}
COMPOUND = (ast.Add, ast.Sub, ast.Mult)


def level(node):
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.FloorDiv):
        return 8
    if isinstance(node, ast.BinOp | ast.BoolOp):
        return OPS[type(node.op)][1]
    if isinstance(node, ast.Compare):
        return OPS[type(node.ops[0])][1]
    if isinstance(node, ast.UnaryOp):
        return 7
    return 8


def operand(node, parent, tight):
    text = expr(node)
    weaker = level(node) < parent or tight and level(node) == parent
    return f"({text})" if weaker else text


def binary(left, op, right):
    symbol, mine = OPS[type(op)]
    return f"{operand(left, mine, False)} {symbol} {operand(right, mine, True)}"


def expr(node):
    if isinstance(node, ast.Constant):
        return str(node.value)
    if isinstance(node, ast.Name):
        return "v" + node.id
    if isinstance(node, ast.Call) and ast.unparse(node) == "len(s)":
        return "vs.len()"
    if isinstance(node, ast.Subscript):
        index = expr(node.slice)
        return f"codes[vs[{index}]]" if node.value.id == "s" else f"vtable[{index}]"
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return "-" + operand(node.operand, 7, True)
    if isinstance(node, ast.BoolOp):
        symbol, mine = OPS[type(node.op)]
        return f" {symbol} ".join(operand(v, mine, True) for v in node.values)
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        return binary(node.left, node.ops[0], node.comparators[0])
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.FloorDiv):
        return f"int({binary(node.left, node.op, node.right)})"
    if isinstance(node, ast.BinOp):
        return binary(node.left, node.op, node.right)
    raise ValueError(ast.dump(node))


class Kernel:
    def __init__(self):
        self.lines = []

    def put(self, depth, text):
        self.lines.append("    " * depth + text)

    def branch(self, depth, node, opener):
        self.put(depth, f"{opener} {expr(node.test)} {{")
        self.block(depth + 1, node.body)
        rest = node.orelse
        if len(rest) == 1 and isinstance(rest[0], ast.If):
            return self.branch(depth, rest[0], "} else if")
        if rest:
            self.put(depth, "} else {")
            self.block(depth + 1, rest)
        self.put(depth, "}")

    def block(self, depth, nodes):
        for node in nodes:
            if isinstance(node, ast.Return):
                self.put(depth, f"return {expr(node.value)}")
            elif isinstance(node, ast.While):
                self.put(depth, f"while {expr(node.test)} {{")
                self.block(depth + 1, node.body)
                self.put(depth, "}")
            elif isinstance(node, ast.If):
                self.branch(depth, node, "if")
            elif ast.unparse(node) == "table = [0] * 257":
                self.put(depth, "vtable = range(0, 257).map(fn(x) => 0)")
            elif isinstance(node, ast.AugAssign) and isinstance(node.op, COMPOUND):
                symbol = OPS[type(node.op)][0]
                self.put(depth, f"{expr(node.target)} {symbol}= {expr(node.value)}")
            elif isinstance(node, ast.AugAssign):
                value = ast.BinOp(node.target, node.op, node.value)
                self.put(depth, f"{expr(node.target)} = {expr(value)}")
            elif isinstance(node, ast.Assign) and len(node.targets) == 1:
                self.put(depth, f"{expr(node.targets[0])} = {expr(node.value)}")
            else:
                raise ValueError(ast.dump(node))

    def render(self, index, task):
        param = "vn" if task in NUMERIC else "vs"
        self.put(0, f"fn q{index}({param}) {{")
        self.block(1, body(task))
        self.put(0, "}")
        return "\n".join(self.lines)


@cache
def kernels():
    return {task: Kernel().render(i, task) for i, task in enumerate(TASKS)}


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        arg = "int(a)" if task in NUMERIC else "a"
        arms.append(f"        {i} => print(q{i}({arg}))")
    lines = "\n".join(arms)
    return f"""// Codong has no ord(): map each one-byte string to its code.
codes = {{}}
for c in range(0, 256) {{
    codes[chr(c)] = c
}}

argv = args.all()
k = int(argv[0])
for a in argv.slice(1) {{
    match k {{
{lines}
    }}
}}
"""


def files():
    return {"suite.cod": "\n\n".join([*kernels().values(), driver()])}


def build(folder, tools):
    """`codong build` writes Go, then runs `go mod tidy` and `go build`.

    The tidy step resolves the runtime's modules; serving them from the local
    module cache keeps the build offline.
    """
    go = ["mise", "x", GO, "--"]
    cache = step([*go, "go", "env", "GOMODCACHE"], cwd=folder).strip()
    env = {
        "TMPDIR": str(tools / "tmp"),
        "GOTOOLCHAIN": "local",
        "GOPROXY": f"file://{cache}/cache/download",
        "GOSUMDB": "off",
        "GOFLAGS": "-p=4",
    }
    step([*go, tools / TOOL, "build", "suite.cod", "-o", ARTIFACT], cwd=folder, env=env)
    return [ARTIFACT]
