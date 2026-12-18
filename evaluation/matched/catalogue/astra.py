"""Astra: the shared trees as Astra functions, run by `astra run` (its tree-walking interpreter).

Astra has one execution route: `astra run` type-checks the file and then
interprets it (`astra package` only copies sources), so the suite is a single
source file. The emitter prints exactly what `astra fmt` prints: two-space
indent, the opening brace of a function on its own line, minimal parentheses,
`x += y` written out as `x = x + y` and the final `return` as the block's
value (kept as `return` before a leading minus, which would otherwise continue
the expression above it). Variables are `let` where first assigned in the
innermost block holding all their uses (`let mut` when assigned again). Int is
i64 with Rust's release arithmetic, so it wraps; `/` and `%` truncate. `and`
and `or` short-circuit. Kernel k runs through one `match` arm per task.

Lists are immutable values, so the scratch table is `range(0, 257).map(...)`
and a write is the functional update `vtable = vtable.set(i, x)`, which the
interpreter performs in place. Text has no byte or character-code accessor, so
the driver turns each string input into a `List[Int]` of its codes once, by
position in a table of all 128 ASCII characters. That table is built with the
documented `\\uXXXX` escapes of `json_parse`, the only way to write most control
characters, as literals escape just `\\t \\n \\r \\0` (the study's inputs use
tab and codes 32 to 122); a character
outside ASCII stops the program instead of reading a wrong code. A list's
`.len()` is O(1) and stays inline.
"""

import ast

from . import step
from ..cases import NUMERIC, TASKS
from ..emit import body

NAME = "Astra"
KEY = "astra"
NOTE = "Runs on its tree-walking interpreter, its only route. Each string input becomes a list of byte values first."
VERSION = "1.0.0 (4be46c1)"
SOURCE = "https://github.com/jaimeam/astra"
REVISION = "4be46c109898f46a6da43c449a2f96f9a7f7cf58"
LICENSE = "MIT OR Apache-2.0"
TOOL = "astra"
DIGEST = "a7e8e741ee3e13d94c131fb9b32a53b22b80aa03ea45161de66549db3fe1a044"
ARTIFACT = "suite.astra"
LAUNCH = ["{tools}/astra", "run", "suite.astra"]
RUN_ENV = {}

INDENT = "  "
# Binding strength from the formatter's binary_prec; unary minus binds tighter.
OPS = {
    ast.Or: ("or", 2),
    ast.And: ("and", 3),
    ast.Eq: ("==", 4),
    ast.NotEq: ("!=", 4),
    ast.Lt: ("<", 5),
    ast.LtE: ("<=", 5),
    ast.Gt: (">", 5),
    ast.GtE: (">=", 5),
    ast.Add: ("+", 6),
    ast.Sub: ("-", 6),
    ast.Mult: ("*", 7),
    ast.FloorDiv: ("/", 7),
    ast.Mod: ("%", 7),
}
UNARY = 8
ATOM = 9


def count(node, name):
    return sum(isinstance(n, ast.Name) and n.id == name for n in ast.walk(node))


def stores(node, name):
    """Assignments to name, including writes into it as a table."""
    out = 0
    for n in ast.walk(node):
        if isinstance(n, (ast.Assign, ast.AugAssign)):
            target = n.targets[0] if isinstance(n, ast.Assign) else n.target
            if isinstance(target, ast.Subscript):
                target = target.value
            out += target.id == name
    return out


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
        self.declare = self.declarations()

    def declarations(self):
        """Map the statement declaring each variable to `let` or `let mut`."""
        names = {n.id for s in self.nodes for n in ast.walk(s) if isinstance(n, ast.Name)}
        out = {}
        for name in names - {"n", "s", "len"}:
            total = sum(count(s, name) for s in self.nodes)
            home = [b for b in blocks(self.nodes) if sum(count(s, name) for s in b) == total][-1]
            first = next(s for s in home if count(s, name))
            if not (isinstance(first, ast.Assign) and ast.unparse(first.targets[0]) == name):
                raise ValueError(f"{self.name}: {name} is used before its declaration")
            if count(first.value, name):
                raise ValueError(f"{self.name}: {name} is read in its own declaration")
            again = sum(stores(s, name) for s in home) > 1
            out[id(first)] = "let mut " if again else "let "
        return out

    def expr(self, node):
        """Render an expression and its binding strength."""
        if isinstance(node, ast.Constant):
            return str(node.value), ATOM
        if isinstance(node, ast.Name):
            return "v" + node.id, ATOM
        if isinstance(node, ast.Subscript):
            return f"v{node.value.id}[{self.expr(node.slice)[0]}]", ATOM
        if isinstance(node, ast.Call):
            return f"v{node.args[0].id}.len()", ATOM
        if isinstance(node, ast.UnaryOp):
            return "-" + self.wrap(node.operand, UNARY), UNARY
        if isinstance(node, ast.BoolOp):
            op, rank = OPS[type(node.op)]
            first, *rest = node.values
            return f" {op} ".join([self.wrap(first, rank), *(self.wrap(v, rank + 1) for v in rest)]), rank
        if isinstance(node, ast.Compare):
            op, rank = OPS[type(node.ops[0])]
            left, right = self.wrap(node.left, rank), self.wrap(node.comparators[0], rank + 1)
            return f"{left} {op} {right}", rank
        op, rank = OPS[type(node.op)]
        return f"{self.wrap(node.left, rank)} {op} {self.wrap(node.right, rank + 1)}", rank

    def wrap(self, node, least):
        text, rank = self.expr(node)
        return text if rank >= least else f"({text})"

    def assign(self, target, text):
        if isinstance(target, ast.Subscript):
            table = f"v{target.value.id}"
            return f"{table} = {table}.set({self.expr(target.slice)[0]}, {text})"
        return f"{self.expr(target)[0]} = {text}"

    def statement(self, st, last=False):
        if isinstance(st, ast.Return):
            # A leading `-` after the closing `}` of a statement would parse as subtraction.
            value = self.expr(st.value)[0]
            return [value if last and not value.startswith("-") else f"return {value}"]
        if isinstance(st, ast.While):
            return [f"while {self.expr(st.test)[0]} {{", *self.block(st.body), "}"]
        if isinstance(st, ast.If):
            first, *rest = self.branches(st)
            return ["if " + first, *rest]
        if isinstance(st, ast.AugAssign):
            op, rank = OPS[type(st.op)]
            text = f"{self.wrap(st.target, rank)} {op} {self.wrap(st.value, rank + 1)}"
            return [self.assign(st.target, text)]
        target, value = st.targets[0], st.value
        if isinstance(value, ast.BinOp) and isinstance(value.left, ast.List):
            text = f"range(0, {value.right.value}).map(fn(_i) {{"
            lines = [text, INDENT + str(value.left.elts[0].value), "})"]
        else:
            lines = [self.expr(value)[0]]
        lines[0] = self.declare.get(id(st), "") + self.assign(target, lines[0])
        return lines

    def branches(self, st):
        lines = [f"{self.expr(st.test)[0]} {{", *self.block(st.body)]
        if len(st.orelse) == 1 and isinstance(st.orelse[0], ast.If):
            rest = self.branches(st.orelse[0])
            return [*lines, "} else if " + rest[0], *rest[1:]]
        if st.orelse:
            return [*lines, "} else {", *self.block(st.orelse), "}"]
        return [*lines, "}"]

    def block(self, statements, top=False):
        out = []
        for j, st in enumerate(statements):
            last = top and j == len(statements) - 1
            out += [INDENT + line for line in self.statement(st, last)]
        return out

    def render(self):
        param = "vn: Int" if self.numeric else "vs: List[Int]"
        return "\n".join([f"fn {self.name}({param}) -> Int", "{", *self.block(self.nodes, True), "}"])


def kernels():
    return {t: Emitter(t).render() for t in TASKS}


HELPERS = r'''module suite

fn ascii() -> Text
{
  let hex = "0123456789abcdef"
  let mut quoted = "\""
  let mut c = 0
  while c < 128 {
    quoted = quoted + "\\u00" + hex.substring(c / 16, c / 16 + 1) + hex.substring(c % 16, c % 16 + 1)
    c = c + 1
  }
  json_parse(quoted + "\"")
}

fn codes(s: Text, table: Text) -> List[Int]
{
  let mut out = []
  for c in s.chars() {
    out = out.push(table.index_of(c).unwrap())
  }
  out
}'''

MAIN = """fn main()
  effects(Console, Env)
{
  let args = Env.args()
  let k = to_int(args[0]).unwrap()
  let table = ascii()
  for a in args.drop(1) {
    println(run(k, a, table))
  }
}
"""


def driver():
    arms = [
        f"    {i} => q{i}(to_int(a).unwrap())" if t in NUMERIC else f"    {i} => q{i}(codes(a, table))"
        for i, t in enumerate(TASKS)
    ]
    return "\n".join(["fn run(k: Int, a: Text, table: Text) -> Int", "{", "  match k {", *arms, "  }", "}"])


def files():
    return {ARTIFACT: "\n\n".join([HELPERS, *kernels().values(), driver(), MAIN])}


def build(folder, tools):
    """Type-check the suite; `astra run` interprets it at launch."""
    step([tools / TOOL, "check", ARTIFACT], cwd=folder)
    return [str(tools / TOOL), "run", ARTIFACT]
