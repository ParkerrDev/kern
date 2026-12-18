"""Sigil: the shared trees as Sigil functions over Int, built natively with `sigil build`.

Every function carries Sigil's mandatory `intent`, `requires`, `ensures` and
`effects` clauses; the kernels declare no contracts and no effects. Sigil has
while loops, if/else, early returns and short-circuit `&&`/`||`, so each tree
maps statement for statement. It has no index expression and no `*r = v`:
the scratch table is a `List<Int>` filled by pushing 257 zeros, read with
`match vtable.get(i)` and written by assigning to the `&mut Int` binding that
`vtable.get_mut(i)` yields (the write-through the compiler's own list tests
use). A String has no byte read; the documented route is `as_bytes()`, bound
once per call, then `bytes.get(i).unwrap_or(0)` as in examples/06-service.
The out-of-range arms (0, or no write) are never taken by the trees.
`byte_len()` is O(1), so `len(s)` stays inline.
Augmented assignments are spelled out as `x = x op y`, and lines follow
`sigil fmt`. Native executables print main's return value, so main ends with
`process.exit(0)`, as the triage probe does.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "Sigil"
KEY = "sigil"
NOTE = "Native build through Cranelift. Every function carries Sigil's mandatory intent, requires, ensures and effects clauses, which count as tokens."
VERSION = "0.0.0 (f0157b4)"
SOURCE = "https://github.com/goodnasubi/sigil"
REVISION = "f0157b4a4f424a362ce2e234d7d695539cd9c8fe"
LICENSE = "MIT"
TOOL = "sigil"
DIGEST = "0c3dfac7b345a60508ac9ba09bbc206c70c4440077564b3d48ce978ae3998b4a"
ARTIFACT = "suite"
LAUNCH = ["./suite"]
RUN_ENV = {}

INDENT = "  "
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
    ast.And: "&&",
    ast.Or: "||",
}
# Binding strength from src/parser/expr.rs: `&&` and `||` never mix unparenthesized
# and comparisons do not chain.
LEVEL = {
    ast.Or: 1,
    ast.And: 1,
    ast.Eq: 2,
    ast.NotEq: 2,
    ast.Lt: 2,
    ast.LtE: 2,
    ast.Gt: 2,
    ast.GtE: 2,
    ast.Add: 3,
    ast.Sub: 3,
    ast.Mult: 4,
    ast.FloorDiv: 4,
    ast.Mod: 4,
}


def level(node):
    if isinstance(node, ast.UnaryOp):
        return 5
    if isinstance(node, ast.BoolOp | ast.BinOp):
        return LEVEL[type(node.op)]
    if isinstance(node, ast.Compare):
        return LEVEL[type(node.ops[0])]
    return 6


class Kernel:
    def __init__(self, task):
        self.nodes = body(task)
        self.numeric = task in NUMERIC
        stores = [
            n.id
            for n in ast.walk(ast.Module(self.nodes, []))
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
        ]
        self.mutable = {n for n in stores if stores.count(n) > 1}
        self.scopes = [set()]
        self.lines = []

    def operand(self, node, parent, tight):
        """Parenthesize where Sigil's grammar would regroup or reject the tree."""
        text = self.expr(node)
        mine = level(node)
        weaker = mine < parent or tight and mine == parent
        return f"({text})" if weaker or mine == 1 == parent else text

    def expr(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            return "v" + node.id
        if isinstance(node, ast.Call) and ast.unparse(node) == "len(s)":
            return "vs.byte_len()"
        if isinstance(node, ast.Subscript):
            index = self.expr(node.slice)
            if node.value.id == "s":
                return f"bytes.get({index}).unwrap_or(0)"
            return f"match vtable.get({index}) {{\0Some(x) => x,\0None => 0,\0}}"
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return "-" + self.operand(node.operand, 5, True)
        if isinstance(node, ast.BoolOp):
            op = f" {OPS[type(node.op)]} "
            return op.join(self.operand(v, 1, False) for v in node.values)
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
        """Lay out a line; a match expression inside it opens its arms one level deeper."""
        parts = line.split("\0")
        for k, part in enumerate(parts):
            depth -= k > 0 and part.startswith("}")
            self.lines.append(INDENT * depth + part)
            depth += k < len(parts) - 1 and part.endswith("{")

    def declared(self, name):
        return any(name in scope for scope in self.scopes)

    def assign(self, depth, target, value):
        if isinstance(target, ast.Subscript):
            return self.element(depth, target, value)
        name = self.expr(target)
        if self.declared(target.id):
            return self.put(depth, f"{name} = {value};")
        self.scopes[-1].add(target.id)
        keyword = "let mut" if target.id in self.mutable else "let"
        self.put(depth, f"{keyword} {name} = {value};")

    def element(self, depth, target, value):
        """Write one table slot through the `&mut Int` that get_mut yields."""
        self.put(depth, f"match vtable.get_mut({self.expr(target.slice)}) {{")
        self.put(depth + 1, "Some(r) => {")
        self.put(depth + 2, f"r = {value};")
        self.put(depth + 1, "}")
        self.put(depth + 1, "None => {}")
        self.put(depth, "}")

    def nested(self, depth, nodes):
        self.scopes.append(set())
        self.block(depth, nodes)
        self.scopes.pop()

    def tail(self, depth, rest):
        while len(rest) == 1 and isinstance(rest[0], ast.If):
            self.put(depth, f"}} else if {self.expr(rest[0].test)} {{")
            self.nested(depth + 1, rest[0].body)
            rest = rest[0].orelse
        if rest:
            self.put(depth, "} else {")
            self.nested(depth + 1, rest)
        self.put(depth, "}")

    def table(self, depth):
        self.scopes[-1].add("table")
        self.put(depth, "let mut vtable = List.new();")
        self.put(depth, "let mut w = 0;")
        self.put(depth, "while w < 257 {")
        self.put(depth + 1, "vtable.push(0);")
        self.put(depth + 1, "w = w + 1;")
        self.put(depth, "}")

    def block(self, depth, nodes):
        for node in nodes:
            if isinstance(node, ast.Return):
                self.put(depth, f"return {self.expr(node.value)};")
            elif isinstance(node, ast.While):
                self.put(depth, f"while {self.expr(node.test)} {{")
                self.nested(depth + 1, node.body)
                self.put(depth, "}")
            elif isinstance(node, ast.If):
                self.put(depth, f"if {self.expr(node.test)} {{")
                self.nested(depth + 1, node.body)
                self.tail(depth, node.orelse)
            elif ast.unparse(node) == "table = [0] * 257":
                self.table(depth)
            elif isinstance(node, ast.AugAssign):
                value = ast.BinOp(node.target, node.op, node.value)
                self.assign(depth, node.target, self.expr(value))
            elif isinstance(node, ast.Assign) and len(node.targets) == 1:
                self.assign(depth, node.targets[0], self.expr(node.value))
            else:
                raise ValueError(ast.dump(node))

    def render(self, index, task):
        arg = "vn: Int" if self.numeric else "vs: &String"
        self.put(0, f"fn q{index}({arg}) -> Int")
        self.put(1, f'intent "{task}"')
        for clause in ("requires none", "ensures none", "effects none"):
            self.put(1, clause)
        self.put(0, "{")
        if any(
            isinstance(n, ast.Subscript) and n.value.id == "s"
            for n in ast.walk(ast.Module(self.nodes, []))
        ):
            self.put(1, "let bytes = vs.as_bytes();")
        self.block(1, self.nodes)
        self.put(0, "}")
        return "\n".join(self.lines)


@cache
def kernels():
    return {task: Kernel(task).render(i, task) for i, task in enumerate(TASKS)}


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        arg = "a.parse_int().unwrap_or(0)" if task in NUMERIC else "&a"
        arms.append(f"    {i} => q{i}({arg}),")
    lines = "\n".join(arms)
    return f"""fn run(k: Int, a: &String) -> Int
  intent "run program k on one input"
  requires none
  ensures none
  effects none
{{
  return match k {{
{lines}
    _ => 0,
  }};
}}

pub fn main() -> Int
  intent "print one answer per input for selector k"
  requires none
  ensures none
  effects console, env, process
{{
  let args = env.args();
  let k = match args.get(0) {{
    Some(s) => s.parse_int().unwrap_or(0),
    None => 0,
  }};
  let mut i = 1;
  while i < args.len() {{
    match args.get(i) {{
      Some(a) => {{
        console.log(&run(k, &a));
      }}
      None => {{}}
    }}
    i = i + 1;
  }}
  process.exit(0);
  return 0;
}}
"""


def files():
    head = "module suite\n  targets server\n  trust none"
    return {"suite.sigil": "\n\n".join([head, *kernels().values(), driver()])}


def build(folder, tools):
    step([tools / TOOL, "build", "--raw-argv", "suite.sigil", "main", "-o", ARTIFACT], cwd=folder)
    return [ARTIFACT]
