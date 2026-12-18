"""Agentica: the shared trees as Agentica functions, compiled to bytecode and run on its VM.

Agentica has while loops, if/elsif/else, early returns, compound assignment and
short-circuit `and`/`or`, so each tree maps statement for statement. Values are
immutable: the scratch table is a `List.repeat(0, 257)` and a write is the
documented functional update `vtable = vtable.set(i, v)` (a persistent vector).
A String has no index, so a kernel that reads bytes binds `vs.bytes` once (the
encoding copies) and indexes that; `vs.bytesize` is O(1) and stays inline.
`agentica compile -o` writes the bytecode that `agentica run` executes with its
default JIT, the route of the VM guide. The layout is what `agentica fmt`
prints, which the build checks.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "Agentica"
KEY = "agentica"
NOTE = "Bytecode for Agentica's C VM with the JIT at its default. Int traps on overflow."
VERSION = "0.46.0"
SOURCE = "https://github.com/agentica-lang/agentica"
REVISION = "828448284c1994424aef65d6fb2901e803e8de24"
LICENSE = "Apache-2.0 WITH LLVM-exception"
TOOL = "dist/bin/agentica"
DIGEST = "622dee95b840a912de50a8424f0264a395418b8f5bcf85db5ce2d8f0870db479"
ARTIFACT = "suite.agcb"
LAUNCH = ["{tools}/dist/bin/agentica", "run", "--", "suite.agcb"]
RUN_ENV = {}

INDENT = "  "
WIDTH = 119
OPS = {
    ast.Or: ("or", 1),
    ast.And: ("and", 2),
    ast.Eq: ("==", 3),
    ast.NotEq: ("!=", 3),
    ast.Lt: ("<", 4),
    ast.LtE: ("<=", 4),
    ast.Gt: (">", 4),
    ast.GtE: (">=", 4),
    ast.Add: ("+", 6),
    ast.Sub: ("-", 6),
    ast.Mult: ("*", 7),
    ast.FloorDiv: ("/", 7),
    ast.Mod: ("%", 7),
}
UNARY, ATOM = 8, 9


def level(node):
    if isinstance(node, ast.UnaryOp):
        return UNARY
    if isinstance(node, ast.BoolOp | ast.BinOp):
        return OPS[type(node.op)][1]
    if isinstance(node, ast.Compare):
        return OPS[type(node.ops[0])][1]
    return ATOM


class Kernel:
    def __init__(self, task):
        self.nodes = body(task)
        self.numeric = task in NUMERIC
        self.lines = []

    def operand(self, node, parent, op, right):
        """Parenthesize as `agentica fmt` does: by precedence, plus its clarifying pairs."""
        text = self.expr(node)
        own = level(node)
        mixed = isinstance(node, ast.BinOp) and parent == own == 7 and type(node.op) is not op
        clarify = (
            mixed
            or parent in (3, 4) and own in (3, 4)
            or op is ast.Or and isinstance(node, ast.BoolOp) and isinstance(node.op, ast.And)
        )
        return f"({text})" if own < parent or right and own == parent or clarify else text

    def expr(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            return "v" + node.id
        if isinstance(node, ast.Call) and ast.unparse(node) == "len(s)":
            return "vs.bytesize"
        if isinstance(node, ast.Subscript):
            index = self.expr(node.slice)
            return f"{'bytes' if node.value.id == 's' else 'vtable'}[{index}]"
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            inner = self.expr(node.operand)
            return f"-{inner}" if level(node.operand) >= UNARY else f"-({inner})"
        if isinstance(node, ast.BoolOp):
            op, mine = OPS[type(node.op)]
            first, *rest = node.values
            parts = [self.operand(first, mine, type(node.op), False)]
            parts += [self.operand(v, mine, type(node.op), True) for v in rest]
            return f" {op} ".join(parts)
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left, op, right = node.left, node.ops[0], node.comparators[0]
        elif isinstance(node, ast.BinOp):
            left, op, right = node.left, node.op, node.right
        else:
            raise ValueError(ast.dump(node))
        text, mine = OPS[type(op)]
        first = self.operand(left, mine, type(op), False)
        return f"{first} {text} {self.operand(right, mine, type(op), True)}"

    def put(self, depth, line):
        self.lines.append(INDENT * depth + line)

    def store(self, depth, target, value):
        if isinstance(target, ast.Subscript):
            index = self.expr(target.slice)
            return self.put(depth, f"vtable = vtable.set({index}, {value})")
        self.put(depth, f"{self.expr(target)} = {value}")

    def branches(self, depth, node, last):
        """An if, elsif chain and else; a last one with an else gives its value from each branch."""
        arms, rest = [(node.test, node.body)], node.orelse
        while len(rest) == 1 and isinstance(rest[0], ast.If):
            arms.append((rest[0].test, rest[0].body))
            rest = rest[0].orelse
        last = last and bool(rest)
        for k, (test, nodes) in enumerate(arms):
            self.put(depth, f"{'elsif' if k else 'if'} {self.expr(test)}")
            self.block(depth + 1, nodes, last)
        if rest:
            self.put(depth, "else")
            self.block(depth + 1, rest, last)
        self.put(depth, "end")

    def statement(self, depth, node, last):
        if isinstance(node, ast.Return):
            value = self.expr(node.value)
            self.put(depth, value if last else f"return {value}")
        elif isinstance(node, ast.While):
            self.put(depth, f"while {self.expr(node.test)}")
            self.block(depth + 1, node.body, False)
            self.put(depth, "end")
        elif isinstance(node, ast.If):
            exit = node.body[0]
            if len(node.body) == 1 and isinstance(exit, ast.Return) and not node.orelse:
                guard = f"return {self.expr(exit.value)} if {self.expr(node.test)}"
                if len(INDENT * depth + guard) <= WIDTH:
                    return self.put(depth, guard)
            self.branches(depth, node, last)
        elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Subscript):
            value = self.expr(ast.BinOp(node.target, node.op, node.value))
            self.store(depth, node.target, value)
        elif isinstance(node, ast.AugAssign):
            op = OPS[type(node.op)][0]
            self.put(depth, f"{self.expr(node.target)} {op}= {self.expr(node.value)}")
        elif ast.unparse(node) == "table = [0] * 257":
            self.put(depth, "vtable = List.repeat(0, 257)")
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            self.store(depth, node.targets[0], self.expr(node.value))
        else:
            raise ValueError(ast.dump(node))

    def block(self, depth, nodes, last):
        """`last` marks the function's value: `agentica fmt` writes it without `return`."""
        for k, node in enumerate(nodes):
            self.statement(depth, node, last and k == len(nodes) - 1)

    def render(self, index):
        arg = "vn: Int" if self.numeric else "vs: String"
        self.put(0, f"def q{index}({arg}) -> Int")
        if any(
            isinstance(n, ast.Subscript) and n.value.id == "s"
            for n in ast.walk(ast.Module(self.nodes, []))
        ):
            self.put(1, "bytes = vs.bytes")
        self.block(1, self.nodes, True)
        self.put(0, "end")
        return "\n".join(self.lines)


@cache
def kernels():
    return {task: Kernel(task).render(i) for i, task in enumerate(TASKS)}


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        arg = "a.to_i!" if task in NUMERIC else "a"
        arms.append(f"      {i} -> q{i}({arg})")
    lines = "\n".join(arms)
    return f"""def main() -> Void
  args = System.args()
  k = args[0].to_i!
  for a in args.drop(1)
    r = case k
{lines}
      _ -> 0
    end

    puts(r)
  end
end
"""


def files():
    return {"suite.agc": "\n\n".join([*kernels().values(), driver()])}


def build(folder, tools):
    agentica = tools / TOOL
    step([agentica, "fmt", "--check", "suite.agc"], cwd=folder)
    step([agentica, "compile", "suite.agc", "-o", "suite.agcb"], cwd=folder)
    return [str(agentica), "run", "--", "suite.agcb"]
