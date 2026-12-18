"""Lumen: the shared kernels as Lumen cells, run on its register VM by `lumen test`.

Loops, branches and early returns map one to one. The tree's C-style `//`
is Lumen's truncating Int `/` (Lumen's `//` floors). Lumen's `and` and `or`
evaluate both operands, so an `and`/`or` whose right operand could fault
(index, division, remainder or call) becomes a `match` on the left operand;
the rest stay `and` and `or`. The documented `if ... then ... else`
expression always yields null in 0.6.3 and a bare `match` inside another
expression loses its value, so the conditional form is `match`, in
parentheses when nested (both bugs are reproduced in the port's probe). The
scratch table is a `list[Int]` comprehension of 257 zeros written with index
assignment. Strings arrive as `list[Int]` byte values with O(1) `len`,
inlined: 0.6.3 has no ord and indexing a Bytes value yields null, so the
driver reads each input's bytes from `hex_encode`. The layout is what
`lumen fmt` prints.

`lumen run FILE` takes no program arguments and prints status lines, main's
value and a timing line on stdout. `lumen test FILE` prints nothing before it
runs the `test_*` cells, so the driver is the cell `test_main`: it reads k and
the inputs from stdin (INPUT = "stdin") and ends the process with the `exit`
builtin before the test report. The test runner runs the VM without the
tiered JIT that `lumen run` enables, which measured no faster on this suite.
The dispatch is split into match cells of 24 arms, since registers are not
reused across arms, and routed by a match rather than `return run0(k, a)`,
which compiles to a tail call that crashes the 0.6.3 VM.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "Lumen"
KEY = "lumen"
NOTE = "Runs through lumen test, because lumen run always prints banner lines on stdout. The test runner skips the JIT that lumen run enables. Reads its inputs on stdin."
NOTE = "Register VM through `lumen test`, since `lumen run` adds status lines to stdout. Reads its inputs on stdin. Faulting and/or become match expressions. Int traps on overflow."
VERSION = "0.6.3"
SOURCE = "https://github.com/alliecatowo/lumen"
REVISION = "067f11c874add6221fb0cdc20b77aed22e811b1d"
LICENSE = "MIT"
TOOL = "lumen"
DIGEST = "05f7e7810812015472c626a50be0921788ce5c227af32027a13041144613b652"
ARTIFACT = "suite.lm"
LAUNCH = ["{tools}/lumen", "test", "suite.lm"]
RUN_ENV = {}
INPUT = "stdin"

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
    ast.And: "and",
    ast.Or: "or",
}
# Binding strength from the Lumen precedence table, lowest first.
LEVEL = {
    ast.Or: 3,
    ast.And: 4,
    ast.Eq: 5,
    ast.NotEq: 5,
    ast.Lt: 5,
    ast.Gt: 5,
    ast.LtE: 5,
    ast.GtE: 5,
    ast.Add: 9,
    ast.Sub: 9,
    ast.Mult: 10,
    ast.FloorDiv: 10,
    ast.Mod: 10,
}
PREFIX, ATOM = 12, 13
GROUP = 24


def faults(e):
    """True when evaluating e could fail: an index, a division, a remainder or a call."""
    for n in ast.walk(e):
        if isinstance(n, (ast.Subscript, ast.Call)):
            return True
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.FloorDiv, ast.Mod)):
            return True
    return False


def level(e):
    if isinstance(e, ast.BoolOp):
        # The match form is a whole operand.
        return ATOM if faults(e.values[-1]) else LEVEL[type(e.op)]
    if isinstance(e, ast.Compare):
        return LEVEL[type(e.ops[0])]
    if isinstance(e, ast.BinOp):
        return LEVEL[type(e.op)]
    if isinstance(e, ast.UnaryOp):
        return PREFIX
    return ATOM


def group(text):
    """Parenthesize a match used inside another expression: bare, 0.6.3 loses its value."""
    return f"({text})" if text.startswith("match ") else text


def pad(depth):
    return "  " * depth


class Kernel:
    def __init__(self, task):
        self.lines = []
        self.scopes = [set()]
        stores = [
            n.id
            for n in ast.walk(ast.Module(body=body(task), type_ignores=[]))
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
        ]
        self.mutated = {n for n in stores if stores.count(n) > 1}

    def visible(self, name):
        return any(name in scope for scope in self.scopes)

    def operand(self, e, floor, depth):
        text = self.expr(e, depth)
        return f"({text})" if level(e) < floor else group(text)

    def logic(self, e, depth):
        """Fold `a and b and c` left to right; a right operand that could fault goes under a match."""
        op = LEVEL[type(e.op)]
        text = self.operand(e.values[0], op, depth)
        for value in e.values[1:]:
            if not faults(value):
                text = f"{group(text)} {OPS[type(e.op)]} {self.operand(value, op + 1, depth)}"
                continue
            right = group(self.expr(value, depth + 1))
            yes, no = (right, "false") if isinstance(e.op, ast.And) else ("true", right)
            inner = pad(depth + 1)
            text = f"match {group(text)}\n{inner}true -> {yes}\n{inner}false -> {no}\n{pad(depth)}end"
        return text

    def expr(self, e, depth):
        if isinstance(e, ast.Constant):
            return str(e.value)
        if isinstance(e, ast.Name):
            if not self.visible(e.id):
                raise ValueError(f"{e.id} is read outside the block that binds it")
            return "v" + e.id
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.USub):
            return "-" + self.operand(e.operand, PREFIX, depth)
        if isinstance(e, ast.Call) and ast.unparse(e) == "len(s)":
            return "len(vs)"
        if isinstance(e, ast.Subscript):
            return f"{self.expr(e.value, depth)}[{self.expr(e.slice, depth)}]"
        if isinstance(e, ast.BoolOp):
            return self.logic(e, depth)
        if isinstance(e, ast.Compare) and len(e.ops) == 1:
            op, left, right = e.ops[0], e.left, e.comparators[0]
        elif isinstance(e, ast.BinOp):
            op, left, right = e.op, e.left, e.right
        else:
            raise ValueError(ast.dump(e))
        x = self.operand(left, LEVEL[type(op)], depth)
        return f"{x} {OPS[type(op)]} {self.operand(right, LEVEL[type(op)] + 1, depth)}"

    def write(self, depth, line):
        self.lines.append(pad(depth) + line)

    def assign(self, e, depth):
        target = e.targets[0]
        if isinstance(target, ast.Name) and target.id == "table":
            if ast.unparse(e.value) != "[0] * 257":
                raise ValueError(ast.unparse(e.value))
            self.scopes[-1].add("table")
            return self.write(depth, "let mut vtable = [0 for _ in 0..257]")
        text = self.expr(e.value, depth)
        if isinstance(target, ast.Name) and not self.visible(target.id):
            self.scopes[-1].add(target.id)
            mut = "mut " if target.id in self.mutated else ""
            return self.write(depth, f"let {mut}v{target.id} = {text}")
        self.write(depth, f"{self.expr(target, depth)} = {text}")

    def augment(self, e, depth):
        place = self.expr(e.target, depth)
        self.write(depth, f"{place} {OPS[type(e.op)]}= {self.expr(e.value, depth)}")

    def nested(self, nodes, depth):
        self.scopes.append(set())
        self.block(nodes, depth)
        self.scopes.pop()

    def branch(self, e, depth, head):
        self.write(depth, f"{head}if {self.expr(e.test, depth)}")
        self.nested(e.body, depth + 1)
        if len(e.orelse) == 1 and isinstance(e.orelse[0], ast.If):
            return self.branch(e.orelse[0], depth, "else ")
        if e.orelse:
            self.write(depth, "else")
            self.nested(e.orelse, depth + 1)
        self.write(depth, "end")

    def block(self, nodes, depth):
        for e in nodes:
            if isinstance(e, ast.Return):
                self.write(depth, f"return {self.expr(e.value, depth)}")
            elif isinstance(e, ast.Assign):
                self.assign(e, depth)
            elif isinstance(e, ast.AugAssign):
                self.augment(e, depth)
            elif isinstance(e, ast.While):
                self.write(depth, f"while {self.expr(e.test, depth)}")
                self.nested(e.body, depth + 1)
                self.write(depth, "end")
            elif isinstance(e, ast.If):
                self.branch(e, depth, "")
            else:
                raise ValueError(ast.dump(e))

    def render(self, index, task):
        if task in NUMERIC:
            self.scopes[0].add("n")
            arg = "vn: Int"
        else:
            self.scopes[0].add("s")
            arg = "vs: list[Int]"
        self.block(body(task), 1)
        return "\n".join([f"cell q{index}({arg}) -> Int", *self.lines, "end"])


@cache
def kernels():
    return {t: Kernel(t).render(i, t) for i, t in enumerate(TASKS)}


HELPERS = """cell number(a: String) -> Int
  return unwrap_or(parse_int(a), 0)
end

cell bytes_of(a: String) -> list[Int]
  let digits = "0123456789abcdef"
  let hex = chars(hex_encode(a))
  let mut out = []
  let mut i = 0
  while i < len(hex)
    out = append(out, 16 * index_of(digits, hex[i]) + index_of(digits, hex[i + 1]))
    i += 2
  end
  return out
end
"""

MAIN = """cell test_main() -> Null
  let lines = split(read_stdin(), "\\n")
  let k = number(lines[0])
  let mut i = 1
  while i < len(lines) - 1
    print(run(k, lines[i]))
    i += 1
  end
  exit(0)
end"""


def match(name, subject, arms):
    head = f"cell {name}(k: Int, a: String) -> Int\n  return match {subject}\n"
    return head + "\n".join([*arms, "    _ -> -1"]) + "\n  end\nend\n"


def dispatch():
    """Match cells of 24 arms: one cell of 96 arms runs out of the VM's 255 registers."""
    tasks, cells, route = list(TASKS), [], []
    for start in range(0, len(tasks), GROUP):
        arms = []
        for i in range(start, start + GROUP):
            arg = "number(a)" if tasks[i] in NUMERIC else "bytes_of(a)"
            arms.append(f"    {i} -> q{i}({arg})")
        part = start // GROUP
        cells.append(match(f"run{part}", "k", arms))
        route.append(f"    {part} -> run{part}(k, a)")
    return "\n".join([*cells, match("run", f"k / {GROUP}", route)])


def files():
    parts = [*(k + "\n" for k in kernels().values()), HELPERS, dispatch(), MAIN]
    return {"suite.lm": "\n".join(parts)}


def build(folder, tools):
    """`lumen check` type-checks the suite; the VM compiles it again at each launch."""
    step([tools / TOOL, "check", "suite.lm"], cwd=folder)
    return [str(tools / TOOL), "test", "suite.lm"]
