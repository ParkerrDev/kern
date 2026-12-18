"""Lom: the shared trees as Lom functions, run by the reference tree-walking interpreter.

`lom FILE -- ARGS` is the documented and default way to run a program; the
interpreter is the reference implementation. The optional WASM backend keeps
only 60 payload bits of an Int (SPEC_FOR_AI 11f, item 7), so it cannot carry
the study's 64-bit values. Lom has no mutable array and no `s[i]`: the one
mutable container is the string-keyed Map, so the scratch table is a Map from
decimal index to Int, read through a shared `at` helper (the Option needs a
`match`) and written with `map_set`. Lom has no char-to-code builtin either:
the driver builds a char-to-code Map once with `char_from_code` and passes each
string input as a Map of its bytes, whose `map_size` is O(1) and is inlined
for `len(s)`. An `if` without `else` that ends a branch followed by `else` or
`elif` would take that `else` (SPEC_FOR_AI 4); the documented remedy, a
trailing `()` statement, is added there. The last top-level `return` becomes
the tail expression (rule 8 of the spec). The layout is `lom fmt` output.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "Lom"
KEY = "lom"
NOTE = "Runs on its reference tree-walking interpreter. The faster WASM backend keeps only 60 bits of an Int, so it does not implement i64."
VERSION = "1.18.0"
SOURCE = "https://github.com/lom-lang/lom"
REVISION = "ff8104708b79fcd813f8c789836b6276a28e51bc"
LICENSE = "Apache-2.0"
TOOL = "lom"
DIGEST = "f4a93231c21c23b3357ad26d2a3787fc5fde57df7ba0a854cc1e8d322191cd23"
ARTIFACT = "suite.lom"
LAUNCH = ["{tools}/lom", "suite.lom", "--"]
RUN_ENV = {}

INDENT = "    "
# Binding strength from LANGUAGE_SPEC 2.3 (low to high).
OPS = {
    ast.Or: ("or", 1),
    ast.And: ("and", 2),
    ast.Eq: ("==", 3),
    ast.NotEq: ("!=", 3),
    ast.Lt: ("<", 3),
    ast.LtE: ("<=", 3),
    ast.Gt: (">", 3),
    ast.GtE: (">=", 3),
    ast.Add: ("+", 5),
    ast.Sub: ("-", 5),
    ast.Mult: ("*", 6),
    ast.FloorDiv: ("/", 6),
    ast.Mod: ("%", 6),
}
UNARY, ATOM = 7, 8

PRELUDE = """from env import { args }
from list import { list_get, list_tail }
from map import { map_empty, map_get, map_set, map_size }
from string import { char_from_code, int_to_string, string_to_int }

fn at(t: Map<Int>, i: Int) -> Int
    match map_get(t, int_to_string(i))
        Some(v) => v
        None => 0
    end
end

fn zeros(n: Int) -> Map<Int>
    let t = map_empty()
    let mut i = 0
    while i < n
        map_set(t, int_to_string(i), 0)
        i = i + 1
    end
    t
end"""


def level(node):
    if isinstance(node, ast.BoolOp | ast.BinOp):
        return OPS[type(node.op)][1]
    if isinstance(node, ast.Compare):
        return OPS[type(node.ops[0])][1]
    return UNARY if isinstance(node, ast.UnaryOp) else ATOM


def open_if(nodes):
    """Does this branch end with an `if` whose last branch has no `else`?"""
    last = nodes[-1] if nodes else None
    while isinstance(last, ast.If) and len(last.orelse) == 1 and isinstance(last.orelse[0], ast.If):
        last = last.orelse[0]
    return isinstance(last, ast.If) and not last.orelse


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
        self.declared = set()
        self.lines = []

    def operand(self, node, parent, tight):
        """Parenthesize only where Lom's precedence would regroup the tree."""
        text = self.expr(node)
        weaker = level(node) < parent or tight and level(node) == parent
        return f"({text})" if weaker else text

    def expr(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            return "v" + node.id
        if isinstance(node, ast.Call) and ast.unparse(node) == "len(s)":
            return "map_size(vs)"
        if isinstance(node, ast.Subscript):
            return f"at(v{node.value.id}, {self.expr(node.slice)})"
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return "-" + self.operand(node.operand, UNARY, True)
        if isinstance(node, ast.BoolOp):
            op, mine = OPS[type(node.op)]
            return f" {op} ".join(self.operand(v, mine, True) for v in node.values)
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left, op, right = node.left, node.ops[0], node.comparators[0]
        elif isinstance(node, ast.BinOp):
            left, op, right = node.left, node.op, node.right
        else:
            raise ValueError(ast.dump(node))
        text, mine = OPS[type(op)]
        compare = isinstance(node, ast.Compare)
        return f"{self.operand(left, mine, compare)} {text} {self.operand(right, mine, True)}"

    def put(self, depth, line):
        self.lines.append(INDENT * depth + line)

    def assign(self, depth, target, value):
        if isinstance(target, ast.Subscript):
            index = self.expr(target.slice)
            return self.put(depth, f"map_set(v{target.value.id}, int_to_string({index}), {value})")
        name = self.expr(target)
        if target.id in self.declared:
            return self.put(depth, f"{name} = {value}")
        self.declared.add(target.id)
        keyword = "let mut" if target.id in self.mutable else "let"
        self.put(depth, f"{keyword} {name} = {value}")

    def branch(self, depth, nodes, more):
        """A then or elif body; `more` says an `else` or `elif` follows it."""
        self.block(depth, nodes)
        if more and open_if(nodes):
            self.put(depth, "()")

    def conditional(self, depth, node):
        self.put(depth, f"if {self.expr(node.test)}")
        self.branch(depth + 1, node.body, bool(node.orelse))
        rest = node.orelse
        while len(rest) == 1 and isinstance(rest[0], ast.If):
            self.put(depth, f"elif {self.expr(rest[0].test)}")
            self.branch(depth + 1, rest[0].body, bool(rest[0].orelse))
            rest = rest[0].orelse
        if rest:
            self.put(depth, "else")
            self.block(depth + 1, rest)
        self.put(depth, "end")

    def block(self, depth, nodes, top=False):
        for k, node in enumerate(nodes):
            if isinstance(node, ast.Return):
                tail = top and k == len(nodes) - 1
                self.put(depth, ("" if tail else "return ") + self.expr(node.value))
            elif isinstance(node, ast.While):
                self.put(depth, f"while {self.expr(node.test)}")
                self.block(depth + 1, node.body)
                self.put(depth, "end")
            elif isinstance(node, ast.If):
                self.conditional(depth, node)
            elif isinstance(node, ast.AugAssign):
                value = ast.BinOp(node.target, node.op, node.value)
                self.assign(depth, node.target, self.expr(value))
            elif ast.unparse(node) == "table = [0] * 257":
                self.declared.add("table")
                self.put(depth, "let vtable = zeros(257)")
            elif isinstance(node, ast.Assign) and len(node.targets) == 1:
                self.assign(depth, node.targets[0], self.expr(node.value))
            else:
                raise ValueError(ast.dump(node))

    def render(self, index):
        arg = "vn: Int" if self.numeric else "vs: Map<Int>"
        self.put(0, f"fn q{index}({arg}) -> Int")
        self.block(1, self.nodes, top=True)
        self.put(0, "end")
        return "\n".join(self.lines)


@cache
def kernels():
    return {task: Kernel(task).render(i) for i, task in enumerate(TASKS)}


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        arg = "string_to_int(a)" if task in NUMERIC else "bytes(codes, a)"
        arms.append(f"        {i} => q{i}({arg})")
    lines = "\n".join(arms)
    return f"""fn bytes(codes: Map<Int>, a: String) -> Map<Int>
    let t = map_empty()
    let mut i = 0
    for c in a
        let v = match map_get(codes, c)
            Some(v) => v
            None => 0
        end
        map_set(t, int_to_string(i), v)
        i = i + 1
    end
    t
end

fn answer(k: Int, codes: Map<Int>, a: String) -> Int
    match k
{lines}
        _ => 0
    end
end

fn main() -> Unit
    let argv = args()
    let codes = map_empty()
    for c in 128
        map_set(codes, char_from_code(c), c)
    end
    let k = string_to_int(list_get(argv, 1))
    for a in list_tail(list_tail(argv))
        println(answer(k, codes, a))
    end
end
"""


def files():
    return {"suite.lom": "\n\n".join([PRELUDE, *kernels().values(), driver()])}


def build(folder, tools):
    lom = tools / TOOL
    step([lom, "fmt", "suite.lom", "--check"], cwd=folder)
    step([lom, "suite.lom", "--check"], cwd=folder)
    return [str(lom), "suite.lom", "--"]
