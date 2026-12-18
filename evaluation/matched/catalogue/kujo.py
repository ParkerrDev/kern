"""Kujo: the shared programs as Kujo functions, run by the release binary's bytecode VM.

`kujo run` with its default VM is the documented way to run a script (the
tree-walking interpreter and the JIT are opt-in flags; the JIT is marked
experimental). Kujo has no `[0] * n`, so the scratch table comes from a shared
`zeros` helper that pushes, the idiom of Kujo's own benchmarks. The driver
passes string inputs as bytes (`utf8_encode`), whose `len` is O(1) and whose
indexing yields byte values. The layout is exactly what `kujo format` prints,
which the build checks.
"""

import ast
import re

from . import step
from ..cases import NUMERIC, TASKS
from ..emit import body

NAME = "Kujo"
KEY = "kujo"
NOTE = "Runs on its default bytecode VM. Int traps on overflow, and string inputs are passed as UTF-8 bytes."
VERSION = "1.10.0"
SOURCE = "https://github.com/kujolang/kujo"
REVISION = "5d1eeca402f0dfbd1450452f796417fad0c5aa00"
LICENSE = "MIT"
TOOL = "kujo"
DIGEST = "9b5e06325724f0cb1a0c1b7ce6903c42def58712f3ce1926d34aa005ef2cc519"
ARTIFACT = "suite.kujo"
LAUNCH = ["{tools}/kujo", "run", "suite.kujo"]
RUN_ENV = {}

OPS = {
    ast.Add: ("+", 5),
    ast.Sub: ("-", 5),
    ast.Mult: ("*", 6),
    ast.FloorDiv: ("/", 6),
    ast.Mod: ("%", 6),
    ast.Lt: ("<", 4),
    ast.LtE: ("<=", 4),
    ast.Gt: (">", 4),
    ast.GtE: (">=", 4),
    ast.Eq: ("==", 3),
    ast.NotEq: ("!=", 3),
    ast.And: ("&&", 2),
    ast.Or: ("||", 1),
}
ATOM = 8
# kujo format's operator groups, in the order it protects them.
GROUPS = (
    (r"\s*(?::=|==|!=|>=|<=|->|\+=|-=|\*=|/=|%=|=>)\s*", True),
    (r"\s*(?:\.\.\.|\?\?|\?\.|::|&&|\|\||\|>)\s*", False),
    (r"\s*(?:\+|-|\*|/|>|<|%|=|!|\?|&|\|)\s*", True),
)


def tidy(line):
    """Space one line the way `kujo format` does."""
    line = re.sub(r",\s*", ", ", line)
    ops = []
    for pattern, spaced in GROUPS:

        def hold(m, spaced=spaced):
            op = m.group().strip()
            ops.append(f" {op} " if spaced else op)
            return f"\ue100{len(ops) - 1}\ue101"

        line = re.sub(pattern, hold, line)
    for a, b in (("( ", "("), (" )", ")"), ("[ ", "["), (" ]", "]"), ("{ ", "{"), (" }", "}")):
        line = line.replace(a, b)
    line = re.sub(r"\s+", " ", line.strip())
    return re.sub("\ue100(\\d+)\ue101", lambda m: ops[int(m.group(1))], line)


def layout(text):
    """Keep each line's indentation and space the rest like `kujo format`."""
    lines = []
    for line in text.split("\n"):
        code = line.lstrip()
        lines.append(line[: len(line) - len(code)] + tidy(code) if code else "")
    return "\n".join(lines)


def count(node, name):
    return sum(isinstance(n, ast.Name) and n.id == name for n in ast.walk(node))


def written(node):
    """The variable an assignment changes (the table for an element write)."""
    target = node.targets[0] if isinstance(node, ast.Assign) else node.target
    return target.id if isinstance(target, ast.Name) else target.value.id


def blocks(statements):
    yield statements
    for st in statements:
        for field in ("body", "orelse"):
            if getattr(st, field, None):
                yield from blocks(getattr(st, field))


class Emitter:
    def __init__(self, task):
        self.name = "q" + str(list(TASKS).index(task))
        self.arg = "n" if task in NUMERIC else "s"
        self.nodes = body(task)
        self.declare = self.declarations()

    def declarations(self):
        """Declare each variable where it is first assigned in the innermost block holding all its uses."""
        names = {n.id for s in self.nodes for n in ast.walk(s) if isinstance(n, ast.Name)}
        out = {}
        for name in names - {self.arg, "len"}:
            total = sum(count(s, name) for s in self.nodes)
            home = [b for b in blocks(self.nodes) if sum(count(s, name) for s in b) == total][-1]
            first = next(s for s in home if count(s, name))
            if not (isinstance(first, ast.Assign) and ast.unparse(first.targets[0]) == name):
                raise ValueError(f"{self.name}: {name} is used before its declaration")
            if count(first.value, name):
                raise ValueError(f"{self.name}: {name} is read in its own declaration")
            writes = sum(
                isinstance(n, (ast.Assign, ast.AugAssign)) and written(n) == name
                for s in self.nodes
                for n in ast.walk(s)
            )
            out[id(first)] = "mut" if writes > 1 else "let"
        return out

    def expr(self, node):
        """Render an expression and its precedence."""
        if isinstance(node, ast.Constant):
            return str(node.value), ATOM
        if isinstance(node, ast.Name):
            return "v" + node.id, ATOM
        if isinstance(node, ast.Subscript):
            return f"v{node.value.id}[{self.expr(node.slice)[0]}]", ATOM
        if isinstance(node, ast.Call):
            return f"len(v{node.args[0].id})", ATOM
        if isinstance(node, ast.UnaryOp):
            return "-" + self.wrap(node.operand, ATOM), 7
        if isinstance(node, ast.BoolOp):
            op, rank = OPS[type(node.op)]
            return op.join(self.wrap(v, rank + 1) for v in node.values), rank
        if isinstance(node, ast.Compare):
            op, left, right = node.ops[0], node.left, node.comparators[0]
        else:
            op, left, right = node.op, node.left, node.right
        text, rank = OPS[type(op)]
        return f"{self.wrap(left, rank)} {text} {self.wrap(right, rank + 1)}", rank

    def wrap(self, node, least):
        text, rank = self.expr(node)
        return text if rank >= least else f"({text})"

    def statement(self, st):
        if isinstance(st, ast.Return):
            return [f"return {self.expr(st.value)[0]}"]
        if isinstance(st, ast.While):
            return [f"while {self.expr(st.test)[0]} {{", *self.block(st.body), "}"]
        if isinstance(st, ast.If):
            first, *rest = self.branches(st)
            return ["if " + first, *rest]
        if isinstance(st, ast.AugAssign):
            return [f"{self.expr(st.target)[0]} {OPS[type(st.op)][0]}= {self.expr(st.value)[0]}"]
        target, value = self.expr(st.targets[0])[0], st.value
        if isinstance(value, ast.BinOp) and isinstance(value.left, ast.List):
            text = f"zeros({value.right.value})"
        else:
            text = self.expr(value)[0]
        if id(st) in self.declare:
            return [f"{self.declare[id(st)]} {target} := {text}"]
        return [f"{target} = {text}"]

    def branches(self, st):
        lines = [f"{self.expr(st.test)[0]} {{", *self.block(st.body)]
        if len(st.orelse) == 1 and isinstance(st.orelse[0], ast.If):
            rest = self.branches(st.orelse[0])
            return [*lines, "} else if " + rest[0], *rest[1:]]
        if st.orelse:
            return [*lines, "} else {", *self.block(st.orelse), "}"]
        return [*lines, "}"]

    def block(self, statements):
        return ["    " + line for st in statements for line in self.statement(st)]

    def render(self):
        return "\n".join([f"func {self.name}(v{self.arg}) {{", *self.block(self.nodes), "}"])


def kernels():
    return {t: layout(Emitter(t).render()) for t in TASKS}


PREFIX = """func zeros(size) {
    mut table := []
    mut i := 0
    while i < size {
        table = push(table, 0)
        i += 1
    }
    return table
}
"""


def driver():
    names = ", ".join(f"q{i}" for i in range(len(TASKS)))
    numeric = ", ".join(str(i) for i, t in enumerate(TASKS) if t in NUMERIC)
    return layout(f"""
let argv := args()
let k := parse_int(argv[0])
let kernel := [{names}][k]
let numeric := contains([{numeric}], k)
mut i := 1
while i < len(argv) {{
    if numeric {{
        print(kernel(parse_int(argv[i])))
    }} else {{
        print(kernel(utf8_encode(argv[i])))
    }}
    i += 1
}}
""")


def files():
    return {ARTIFACT: "\n".join([PREFIX, "\n\n".join(kernels().values()), driver()])}


def build(folder, tools):
    """Check the source compiles and is already formatted, then run it on the VM."""
    kujo = str(tools / TOOL)
    step([kujo, "check", ARTIFACT], cwd=folder)
    step([kujo, "format", "--check", ARTIFACT], cwd=folder)
    return [kujo, "run", ARTIFACT]
