"""Raptor: the shared trees as Raptor subs, compiled natively with `raptor -cc compile`.

Raptor documents two ways to run a program: the default Go VM (`raptor
script.rp`) and the `--cc` backend, which transpiles to C11 and builds a
standalone native executable with gcc at the optimisation level it picks
itself. The `--cc` binary is the documented route to a deployable program and
the one the project's own benchmarks set against C, so the suite is built that
way. Subs map the trees statement for statement, in the brace style of the
official examples (no parentheses around conditions, `} elsif`). `//` is
Raptor's defined-or, so integer division is `div` (truncating, like `%`), and
`x //= y` is written out as `$x = $x div y`, as Raptor has no `div=`. A string
kernel takes its input as the byte array `unpack("C*", $s)`, the documented
byte view of a string, built once per input by the driver; its `.elems()` is
O(1) and stays inline. The scratch table is `[0] xx 257`. `&&` and `||` short
circuit, and Int is a 64-bit integer.
"""

import ast

from . import step
from ..cases import NUMERIC, TASKS
from ..emit import body

NAME = "Raptor"
KEY = "raptor"
NOTE = "Native build through C11 with its --cc backend at gcc -O2."
VERSION = "f54eaaf"
SOURCE = "https://github.com/xyzzyapps/raptor"
REVISION = "f54eaafb2d6e3a587114304b24e7c56624b16a2e"
LICENSE = "Artistic-2.0"
TOOL = "raptor"
DIGEST = "e53a51c751ca80c5bdddaf26d19e141a81fa4e8262bded23f32e1ac5ea4010a0"
ARTIFACT = "suite"
LAUNCH = ["./suite"]
RUN_ENV = {}

INDENT = "    "
WIDTH = 80
# Binding strength from runtime/parser.go (getPrecedence); unary minus binds tighter.
OPS = {
    ast.Or: ("||", 1),
    ast.And: ("&&", 2),
    ast.Eq: ("==", 4),
    ast.NotEq: ("!=", 4),
    ast.Lt: ("<", 4),
    ast.LtE: ("<=", 4),
    ast.Gt: (">", 4),
    ast.GtE: (">=", 4),
    ast.Add: ("+", 6),
    ast.Sub: ("-", 6),
    ast.Mult: ("*", 7),
    ast.FloorDiv: ("div", 7),
    ast.Mod: ("%", 7),
}
UNARY = 8
ATOM = 9


def count(node, name):
    return sum(isinstance(n, ast.Name) and n.id == name for n in ast.walk(node))


def blocks(statements):
    yield statements
    for st in statements:
        for field in ("body", "orelse"):
            if getattr(st, field, None):
                yield from blocks(getattr(st, field))


class Emitter:
    def __init__(self, task):
        self.name = "q" + str(list(TASKS).index(task))
        self.numeric = task in NUMERIC
        self.nodes = body(task)
        self.arrays = {"s"} | {
            n.targets[0].id
            for s in self.nodes
            for n in ast.walk(s)
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.BinOp) and isinstance(n.value.left, ast.List)
        }
        self.declare = self.declarations()

    def declarations(self):
        """Declare each variable with `my` where it is first assigned in the innermost block holding all its uses."""
        names = {n.id for s in self.nodes for n in ast.walk(s) if isinstance(n, ast.Name)}
        out = set()
        for name in names - {"n", "s", "len"}:
            total = sum(count(s, name) for s in self.nodes)
            home = [b for b in blocks(self.nodes) if sum(count(s, name) for s in b) == total][-1]
            first = next(s for s in home if count(s, name))
            if not (isinstance(first, ast.Assign) and ast.unparse(first.targets[0]) == name):
                raise ValueError(f"{self.name}: {name} is used before its declaration")
            if count(first.value, name):
                raise ValueError(f"{self.name}: {name} is read in its own declaration")
            out.add(id(first))
        return out

    def var(self, name):
        return ("@v" if name in self.arrays else "$v") + name

    def expr(self, node):
        """Render an expression and its binding strength."""
        if isinstance(node, ast.Constant):
            return str(node.value), ATOM
        if isinstance(node, ast.Name):
            return self.var(node.id), ATOM
        if isinstance(node, ast.Subscript):
            return f"{self.var(node.value.id)}[{self.expr(node.slice)[0]}]", ATOM
        if isinstance(node, ast.Call):
            return f"{self.var(node.args[0].id)}.elems()", ATOM
        if isinstance(node, ast.UnaryOp):
            return "-" + self.wrap(node.operand, ATOM), UNARY
        if isinstance(node, ast.BoolOp):
            op, rank = OPS[type(node.op)]
            return f" {op} ".join(self.wrap(v, rank + 1) for v in node.values), rank
        if isinstance(node, ast.Compare):
            op, rank = OPS[type(node.ops[0])]
            # Comparisons chain in Raptor, so neither side may be a bare comparison.
            left, right = self.wrap(node.left, rank + 1), self.wrap(node.comparators[0], rank + 1)
            return f"{left} {op} {right}", rank
        op, rank = OPS[type(node.op)]
        return f"{self.wrap(node.left, rank)} {op} {self.wrap(node.right, rank + 1)}", rank

    def wrap(self, node, least):
        text, rank = self.expr(node)
        return text if rank >= least else f"({text})"

    def statement(self, st):
        if isinstance(st, ast.Return):
            return [f"return {self.expr(st.value)[0]};"]
        if isinstance(st, ast.While):
            return [f"while {self.expr(st.test)[0]} {{", *self.block(st.body), "}"]
        if isinstance(st, ast.If):
            first, *rest = self.branches(st)
            return ["if " + first, *rest]
        if isinstance(st, ast.AugAssign):
            target = self.expr(st.target)[0]
            if isinstance(st.op, ast.FloorDiv):
                return [f"{target} = {target} div {self.wrap(st.value, OPS[ast.FloorDiv][1] + 1)};"]
            return [f"{target} {OPS[type(st.op)][0]}= {self.expr(st.value)[0]};"]
        target, value = self.expr(st.targets[0])[0], st.value
        if isinstance(value, ast.BinOp) and isinstance(value.left, ast.List):
            text = f"[{value.left.elts[0].value}] xx {value.right.value}"
        else:
            text = self.expr(value)[0]
        return [f"{'my ' if id(st) in self.declare else ''}{target} = {text};"]

    def branches(self, st):
        lines = [f"{self.expr(st.test)[0]} {{", *self.block(st.body)]
        if len(st.orelse) == 1 and isinstance(st.orelse[0], ast.If):
            rest = self.branches(st.orelse[0])
            return [*lines, "} elsif " + rest[0], *rest[1:]]
        if st.orelse:
            return [*lines, "} else {", *self.block(st.orelse), "}"]
        return [*lines, "}"]

    def block(self, statements):
        return [INDENT + line for st in statements for line in self.statement(st)]

    def render(self):
        param = "$vn" if self.numeric else "@vs"
        return "\n".join([f"sub {self.name}({param}) {{", *self.block(self.nodes), "}"])


def kernels():
    return {t: Emitter(t).render() for t in TASKS}


def fill(head, items, tail):
    """Break a comma list after the item that would pass WIDTH columns."""
    lines, line = [], head
    for item in items:
        if len(line) + len(item) + 2 > WIDTH and line.strip():
            lines.append(line.rstrip())
            line = INDENT
        line += item + ", "
    return "\n".join([*lines, line[:-2] + tail])


def driver():
    refs = [f"&q{i}" for i in range(len(TASKS))]
    numeric = [str(i) for i, t in enumerate(TASKS) if t in NUMERIC]
    return "\n".join(
        [
            fill("my @kernels = [", refs, "];"),
            "my @inputs = @*ARGS;",
            "my $k = int(shift(@inputs));",
            "my $kernel = @kernels[$k];",
            fill("my $numeric = $k == any(", numeric, ");"),
            "for @inputs -> $arg {",
            "    if $numeric {",
            "        say $kernel(int($arg));",
            "    } else {",
            '        say $kernel(unpack("C*", $arg));',
            "    }",
            "}",
            "",
        ]
    )


def files():
    return {"suite.rp": "\n\n".join([*kernels().values(), driver()])}


def build(folder, tools):
    """Compile the suite to a native executable through the `--cc` backend."""
    step([tools / TOOL, "-cc", "-o", ARTIFACT, "compile", "suite.rp"], cwd=folder)
    return [ARTIFACT]
