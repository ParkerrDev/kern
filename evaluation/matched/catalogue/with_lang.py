"""With: the shared trees as With functions over i64, built natively with `with build --release`.

With has while loops, if/else, early returns, augmented assignment and fixed
`[i64; 257]` arrays, so each tree maps statement for statement. A `&str` is a
pointer and a length, so `vs.len()` stays inline. A byte read `vs[i]` is a u8;
`as i64` widens it, as `u8 - u8` would otherwise trap below zero. The final
`return` is the trailing expression, as the idiomatic guide asks; this release
rejects the guide's `if c then return x`, so guards are `if c: return x`. The
text is a fixpoint of `with fmt`, whose token-level spacing writes `& str`,
`- 1` and `2 .. n`, keeps a one-statement block on its header line within 100
columns, and drops the blank line after a function that ends in a number.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "With"
KEY = "with"
NOTE = "Native release build through LLVM. Overflow panics and every index is checked."
VERSION = "0.16.1"
SOURCE = "https://github.com/withlang-dev/with/releases/tag/v0.16.1"
REVISION = "b36a3ae3ea6869178ef517621d63dc1edc2a6e4b"
LICENSE = "MIT"
TOOL = "bin/with"
DIGEST = "d51020c53ce0a03872aa80632bf2fef03c0a213089528ee190ef1df71429b6e0"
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
    ast.Eq: "==",
    ast.NotEq: "!=",
    ast.Lt: "<",
    ast.LtE: "<=",
    ast.Gt: ">",
    ast.GtE: ">=",
    ast.And: "and",
    ast.Or: "or",
}
# Binding strength from docs/spec/030_grammar.md; `as` binds tighter than `*`.
LEVEL = {
    ast.Or: 1,
    ast.And: 2,
    ast.Eq: 3,
    ast.NotEq: 3,
    ast.Lt: 4,
    ast.LtE: 4,
    ast.Gt: 4,
    ast.GtE: 4,
    ast.Add: 12,
    ast.Sub: 12,
    ast.Mult: 13,
    ast.FloorDiv: 13,
    ast.Mod: 13,
}
CAST, UNARY, ATOM = 13.5, 14, 15
WIDTH = 100


def level(node):
    if isinstance(node, ast.BoolOp | ast.BinOp):
        return LEVEL[type(node.op)]
    if isinstance(node, ast.Compare):
        return LEVEL[type(node.ops[0])]
    if isinstance(node, ast.UnaryOp):
        return UNARY
    if isinstance(node, ast.Subscript) and node.value.id == "s":
        return CAST
    return ATOM


class Kernel:
    def __init__(self, task):
        self.nodes = body(task)
        self.numeric = task in NUMERIC
        stores = [
            n.id
            for n in ast.walk(ast.Module(self.nodes, []))
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
        ]
        self.mutable = {n for n in stores if stores.count(n) > 1} | {"table"}
        self.declared = set()
        self.lines = []

    def operand(self, node, parent, tight):
        """Parenthesize only where With's precedence would regroup the tree."""
        text = self.expr(node)
        weaker = level(node) < parent or tight and level(node) == parent
        return f"({text})" if weaker else text

    def expr(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            return "v" + node.id
        if isinstance(node, ast.Call) and ast.unparse(node) == "len(s)":
            return "vs.len()"
        if isinstance(node, ast.Subscript):
            index = self.expr(node.slice)
            if node.value.id == "s":
                return f"vs[{index}] as i64"
            return f"vtable[{index}]"
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return "- " + self.operand(node.operand, UNARY, False)
        if isinstance(node, ast.BoolOp):
            op = f" {OPS[type(node.op)]} "
            return op.join(self.operand(v, level(node), True) for v in node.values)
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left, op, right = node.left, node.ops[0], node.comparators[0]
        elif isinstance(node, ast.BinOp):
            left, op, right = node.left, node.op, node.right
        else:
            raise ValueError(ast.dump(node))
        compare = isinstance(node, ast.Compare)
        mine = level(node)
        return (
            f"{self.operand(left, mine, compare)} {OPS[type(op)]} "
            f"{self.operand(right, mine, True)}"
        )

    def put(self, depth, line):
        self.lines.append(INDENT * depth + line)

    def statement(self, node):
        """One simple statement as text, or None for a block statement."""
        if isinstance(node, ast.Return):
            return f"return {self.expr(node.value)}"
        if isinstance(node, ast.AugAssign):
            op = OPS[type(node.op)]
            return f"{self.expr(node.target)} {op}= {self.expr(node.value)}"
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            return None
        target = node.targets[0]
        if ast.unparse(node) == "table = [0] * 257":
            value = "[0; 257]"
        else:
            value = self.expr(node.value)
        name = self.expr(target)
        if isinstance(target, ast.Subscript) or target.id in self.declared:
            return f"{name} = {value}"
        self.declared.add(target.id)
        keyword = "var" if target.id in self.mutable else "let"
        return f"{keyword} {name} = {value}"

    def header(self, depth, head, nodes):
        """A block under head: one simple statement stays on the header line."""
        if len(nodes) == 1 and not isinstance(nodes[0], ast.If | ast.While):
            line = f"{head}: {self.statement(nodes[0])}"
            if len(INDENT * depth + line) <= WIDTH:
                return self.put(depth, line)
        self.put(depth, head + ":")
        self.block(depth + 1, nodes)

    def block(self, depth, nodes):
        for node in nodes:
            if isinstance(node, ast.While):
                self.header(depth, f"while {self.expr(node.test)}", node.body)
            elif isinstance(node, ast.If):
                self.branch(depth, node, "if")
            else:
                text = self.statement(node)
                if text is None:
                    raise ValueError(ast.dump(node))
                self.put(depth, text)

    def branch(self, depth, node, keyword):
        self.header(depth, f"{keyword} {self.expr(node.test)}", node.body)
        rest = node.orelse
        if len(rest) == 1 and isinstance(rest[0], ast.If):
            return self.branch(depth, rest[0], "else if")
        if rest:
            self.header(depth, "else", rest)

    def render(self, index):
        arg = "vn: i64" if self.numeric else "vs: & str"
        self.put(0, f"fn q{index}({arg}) -> i64:")
        *nodes, last = self.nodes
        self.block(1, nodes)
        if not isinstance(last, ast.Return):
            raise ValueError(ast.dump(last))
        self.put(1, self.expr(last.value))
        return "\n".join(self.lines)


@cache
def kernels():
    return {task: Kernel(task).render(i) for i, task in enumerate(TASKS)}


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        arg = "a as i64" if task in NUMERIC else "a"
        arms.append(f"        {i} => q{i}({arg})")
    lines = "\n".join(arms)
    return f"""fn answer(k: i64, a: & str) -> i64:
    match k:
{lines}
        _ => unreachable()

fn main:
    let argv = args()
    let k = argv[1] as i64
    for i in 2 .. argv.len(): print(answer(k, argv[i]))
"""


def files():
    # `with fmt` keeps no blank line after a function ending in a number.
    gap = lambda text: "\n" if text[-1].isdigit() else "\n\n"
    return {"suite.with": "".join(k + gap(k) for k in kernels().values()) + driver()}


def build(folder, tools):
    env = {"XDG_CACHE_HOME": str(tools / "cache")}
    step([tools / TOOL, "build", "suite.with", "--release", "-o", "suite"], cwd=folder, env=env)
    return ["suite"]
