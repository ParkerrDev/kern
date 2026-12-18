"""Hale: the shared trees as Hale functions over Int, built natively with `hale build`.

Hale has while loops, if/else, early returns and fixed `[Int; 257]` arrays, so
each tree maps statement for statement. A String has no `s[i]` byte read; the
documented O(1) route is a `std::str::ByteView` built once per call and read
with `std::str::byte_at`. `len(s)` on a parameter is measured once per value
(CHANGELOG, GH #1947), so it stays inline. Augmented assignments are spelled
out as `x = x op y`, as in the shared C kernels. Lines follow `hale fmt`,
including its wrapping of lines over 100 columns, and `main` dispatches each
input with a `match` on k.
"""

import ast
from functools import cache
import re

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "Hale"
KEY = "hale"
NOTE = "Native build at LLVM O3 for the host CPU. Strings are read through a bounds-checked byte view copied once per call."
VERSION = "0.50.0"
SOURCE = "https://github.com/hale-lang/hale"
REVISION = "abe469997864264cc11a49d86e8004e6fc4f2bcb"
LICENSE = "Apache-2.0"
TOOL = "hale"
DIGEST = "940838c477c5d8acc985841ed3a1e407146c696ce97b6a70a1bc157d5abd2561"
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
    ast.And: "&&",
    ast.Or: "||",
}
# Binding strength from spec/precedence.md.
LEVEL = {
    ast.Or: 2,
    ast.And: 3,
    ast.Eq: 5,
    ast.NotEq: 5,
    ast.Lt: 6,
    ast.LtE: 6,
    ast.Gt: 6,
    ast.GtE: 6,
    ast.Add: 11,
    ast.Sub: 11,
    ast.Mult: 12,
    ast.FloorDiv: 12,
    ast.Mod: 12,
}


def level(node):
    if isinstance(node, ast.BoolOp | ast.BinOp | ast.UnaryOp):
        return 13 if isinstance(node, ast.UnaryOp) else LEVEL[type(node.op)]
    if isinstance(node, ast.Compare):
        return LEVEL[type(node.ops[0])]
    return 14


# `hale fmt` breaks a line wider than WIDTH columns. What follows ports the
# rules of crates/hale-syntax/src/fmt.rs (wrap_line, break_segment,
# greedy_breaks) that the kernels' lines reach, so they come out formatted.
WIDTH = 100
TOKEN = re.compile(r"( ?)(::|&&|\|\||==|!=|<=|>=|->|\w+|\S)")
KEYWORDS = {"fn", "let", "mut", "if", "else", "while", "return", "match", "or"}
BINARY = {"+", "-", "*", "/", "%", "=", "==", "!=", "<", ">", "<=", ">=", "&&", "||", "->"}
OPEN, CLOSE = "([{", ")]}"


class Item:
    def __init__(self, text, space, comma=False):
        self.text, self.space, self.comma = text, space, comma
        self.newline = self.nobreak = False


def ends_operand(item):
    """Can this token end an operand (so a following `-` is binary)?"""
    if item is None or item.text in KEYWORDS:
        return False
    return item.text[0].isalnum() or item.text[0] == "_" or item.text in CLOSE


def continues(last, first):
    return first.text in BINARY or last is not None and last.text in BINARY


def render(items, stack):
    """Lay the items out as fmt's emitter does: (lines, column span of each item)."""
    stack, lines, cols, last, text = list(stack), [], [], None, None
    for item in items:
        if item.comma:
            text += ","
            cols.append(None)
            continue
        if text is None or item.newline:
            if text is not None:
                lines.append(text)
            if item.text in CLOSE:
                indent = stack[-1] if stack else 0
            else:
                indent = (stack[-1] + 1 if stack else 0) + continues(last, item)
            text = INDENT * indent
        elif item.space:
            text += " "
        cols.append((len(lines), len(text), len(text) + len(item.text)))
        text += item.text
        if item.text in OPEN:
            stack.append(indent)
        elif item.text in CLOSE:
            stack.pop()
        last = item
    return [*lines, text], cols


def apply(items, a, b, breaks, commas):
    fresh = False
    for k in breaks:
        if a < k < b and not items[k].newline:
            items[k].newline = fresh = True
    if fresh:
        for k in sorted(set(commas), reverse=True):
            items.insert(k + 1, Item(",", False, comma=True))
    return fresh


def greedy(toks, ops, cols, items, breaks):
    """A `+`/`-` chain: as many terms on a line as fit."""
    first = cols[toks[0]]
    before = [item for item in items[: toks[0]] if not item.comma]
    cont = first[1] + (0 if continues(before[-1] if before else None, items[toks[0]]) else 4)

    def piece(p, q):
        s, e = cols[toks[p]], cols[toks[q]]
        return e[2] - s[1] if s[0] == e[0] else 1 << 60

    cur, added = piece(0, ops[0] - 1) + first[1], False
    for k, op in enumerate(ops):
        w = piece(op, ops[k + 1] - 1 if k + 1 < len(ops) else len(toks) - 1)
        if cur + 1 + w > WIDTH:
            breaks.append(toks[op])
            cur, added = cont + w, True
        else:
            cur += 1 + w
    if not added:
        breaks.append(toks[ops[-1]])


def call(items, k):
    """Does the group opened at item k take a trailing comma (a call's arguments)?"""
    before = items[k - 1].text if k else ""
    named = re.fullmatch(r"[A-Za-z_]\w*", before) and before not in KEYWORDS
    return items[k].text == "(" and bool(named or before in ")]")


def split(items, a, b, cols):
    """One round of break_segment on items[a:b]; False when nothing is left to break."""
    toks = [k for k in range(a, b) if not items[k].comma]
    n = len(toks)
    if n < 2:
        return False
    text = [items[k].text for k in toks]
    depth, close, stack = [0] * n, [None] * n, []
    for p, t in enumerate(text):
        if t in OPEN:
            depth[p] = len(stack)
            stack.append(p)
        else:
            if t in CLOSE and stack:
                close[stack.pop()] = p
            depth[p] = len(stack)
    unclosed = stack[0] if stack else None
    block = unclosed if unclosed == n - 1 and text[unclosed] == "{" else None
    breaks, commas = [], []
    for mark in ";,":
        breaks += [toks[p] + 1 for p in range(n - 1) if depth[p] == 0 and text[p] == mark]
        if apply(items, a, b, breaks, commas):
            return True
    for op in ("||", "&&"):
        chain = [toks[p] for p in range(1, n) if depth[p] == 0 and text[p] == op]
        if chain:
            breaks += chain + ([toks[block]] if block is not None else [])
            if apply(items, a, b, breaks, commas):
                return True
            break
    adds = [
        p
        for p in range(1, n)
        if depth[p] == 0 and text[p] in "+-" and ends_operand(items[toks[p - 1]])
    ]
    if adds:
        greedy(toks, adds, cols, items, breaks)
        breaks += [toks[block]] if block is not None else []
        if apply(items, a, b, breaks, commas):
            return True
    best = None
    for p in range(n):
        c = close[p]
        if c is None or depth[p] or c <= p + 1 or text[p] == "{":
            continue
        if text[p] == "[" and p and ends_operand(items[toks[p - 1]]):
            continue
        o, e = cols[toks[p]], cols[toks[c]]
        w = e[2] - o[1] if o[0] == e[0] else 1 << 60
        if best is None or w >= best[0]:
            best = (w, p)
    if best:
        p = best[1]
        c = close[p]
        breaks.append(toks[p] + 1)
        breaks += [toks[q] + 1 for q in range(p + 1, c - 1) if depth[q] == 1 and text[q] == ","]
        breaks.append(toks[c])
        if text[c - 1] != "," and call(items, toks[p]):
            commas.append(toks[c - 1])
        if apply(items, a, b, breaks, commas):
            return True
        commas.clear()
    if unclosed is not None and unclosed < n - 1:
        breaks.append(toks[unclosed] + 1)
        breaks += [toks[q] + 1 for q in range(unclosed + 1, n - 1) if depth[q] == 1 and text[q] in ",;"]
        return apply(items, a, b, breaks, commas)
    return False


def wrap(depth, line):
    """Indent one statement line and break it where `hale fmt` would."""
    if len(INDENT * depth + line) <= WIDTH:
        return [INDENT * depth + line]
    items = [Item(t, s == " ") for s, t in TOKEN.findall(line)]
    stack = range(depth + (items[0].text in CLOSE))
    while True:
        lines, cols = render(items, stack)
        starts = [k for k, item in enumerate(items) if k == 0 or item.newline]
        target = next(
            (
                (a, b)
                for a, b, text in zip(starts, [*starts[1:], len(items)], lines)
                if not items[a].nobreak and len(text) > WIDTH
            ),
            None,
        )
        if target is None:
            return lines
        if not split(items, *target, cols):
            items[target[0]].nobreak = True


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
        """Parenthesize only where Hale's precedence would regroup the tree."""
        text = self.expr(node)
        weaker = level(node) < parent or tight and level(node) == parent
        return f"({text})" if weaker else text

    def expr(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            return "v" + node.id
        if isinstance(node, ast.Call) and ast.unparse(node) == "len(s)":
            return "len(vs)"
        if isinstance(node, ast.Subscript):
            index = self.expr(node.slice)
            if node.value.id == "s":
                return f"std::str::byte_at(view, {index})"
            return f"vtable[{index}]"
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return "-" + self.operand(node.operand, 13, True)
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
        self.lines.extend(wrap(depth, line))

    def assign(self, depth, target, value):
        if isinstance(target, ast.Subscript):
            return self.put(depth, f"{self.expr(target)} = {value};")
        name = self.expr(target)
        if target.id in self.declared:
            return self.put(depth, f"{name} = {value};")
        self.declared.add(target.id)
        keyword = "let mut" if target.id in self.mutable else "let"
        self.put(depth, f"{keyword} {name} = {value};")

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
                self.put(depth, "let mut vtable = [0; 257];")
            elif isinstance(node, ast.Assign) and len(node.targets) == 1:
                self.assign(depth, node.targets[0], self.expr(node.value))
            else:
                raise ValueError(ast.dump(node))

    def render(self, index):
        arg = "vn: Int" if self.numeric else "vs: String"
        self.put(0, f"fn q{index}({arg}) -> Int {{")
        if any(
            isinstance(n, ast.Subscript) and n.value.id == "s"
            for n in ast.walk(ast.Module(self.nodes, []))
        ):
            self.put(1, "let view = std::str::bytes_view(vs);")
        self.block(1, self.nodes)
        self.put(0, "}")
        return "\n".join(self.lines)


@cache
def kernels():
    return {task: Kernel(task).render(i) for i, task in enumerate(TASKS)}


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        arg = "std::str::parse_int(a) or 0" if task in NUMERIC else "a"
        arms.append(f"            {i} -> q{i}({arg}),")
    lines = "\n".join(arms)
    return f"""fn main() {{
    let k = std::str::parse_int(std::env::arg(1)) or 0;
    let mut i = 2;
    while i < std::env::args_count() {{
        let a = std::env::arg(i);
        println(match k {{
{lines}
            _ -> 0,
        }});
        i = i + 1;
    }}
}}
"""


def files():
    return {"suite.hl": "\n\n".join([*kernels().values(), driver()])}


def build(folder, tools):
    step([tools / TOOL, "build", "suite.hl"], cwd=folder)
    return ["suite"]
