"""Truss: the shared trees as Truss functions over Int64, built natively with `truss build`.

Truss has while loops, if/else, early returns, short-circuit `and`/`or` and
fixed `[Int64; 257]` arrays, so each tree maps statement for statement. A
string is the argument's bytes lent as an exact `&Slice<UInt8>`, whose `len`
is a field, so `len(s)` stays inline. Slice and array indices are
`UnsignedWord` and bytes are `UInt8`, so reads convert with the checked
`UnsignedWord(..)` and `Int64(..)`. Truss has no compound assignment, so those
are spelled out, and a literal takes its type from context, so a declaration
whose value has no typed operand is annotated `: Int64`. The final return is
the body's tail value, and a `while` or else-less `if` around one simple
statement sits on one line, as in the library; the text is what `truss format`
leaves unchanged. Arguments come from the bundled `Process` contract, numbers
are parsed and printed with the bundled `Numbers` contract, and `answer`
dispatches with an `if` chain on k, since `match` takes only enum variants.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "Truss"
KEY = "truss"
NOTE = "Static native executable from the self-hosted compiler, which has no release flag. Int64 traps on overflow."
VERSION = "1.0.0"
SOURCE = "https://github.com/finiteloop/truss"
REVISION = "281b9611f459b8e43b5934046649de40edeff162"
LICENSE = "Apache-2.0"
TOOL = "toolchain/share/truss/truss-compiler"
DIGEST = "453dd7c8a12d4eb559f206cdcfdf71e926ec8cc02fddb101ecad7bb4453776fc"
ARTIFACT = "suite"
LAUNCH = ["./suite"]
RUN_ENV = {}

INDENT = "    "
OPS = {
    ast.Add: "+",
    ast.Sub: "-",
    ast.Mult: "*",
    ast.FloorDiv: "/",
    ast.Mod: "modulo",
    ast.Eq: "==",
    ast.NotEq: "!=",
    ast.Lt: "<",
    ast.LtE: "<=",
    ast.Gt: ">",
    ast.GtE: ">=",
    ast.And: "and",
    ast.Or: "or",
}
# Binding strength from docs/language/reference-language.md.
LEVEL = {
    ast.Or: 1,
    ast.And: 2,
    ast.Eq: 3,
    ast.NotEq: 3,
    ast.Lt: 4,
    ast.LtE: 4,
    ast.Gt: 4,
    ast.GtE: 4,
    ast.Add: 5,
    ast.Sub: 5,
    ast.Mult: 6,
    ast.FloorDiv: 6,
    ast.Mod: 6,
}
SIMPLE = ast.Assign | ast.AugAssign | ast.Return


def level(node):
    if isinstance(node, ast.BoolOp | ast.BinOp):
        return LEVEL[type(node.op)]
    if isinstance(node, ast.Compare):
        return LEVEL[type(node.ops[0])]
    return 7 if isinstance(node, ast.UnaryOp) else 8


def typed(node):
    """Does the expression contain an operand whose type is not a bare literal's?"""
    return any(isinstance(n, ast.Name | ast.Subscript | ast.Call) for n in ast.walk(node))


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
        """Parenthesize only where Truss's precedence would regroup the tree."""
        text = self.expr(node)
        weaker = level(node) < parent or tight and level(node) == parent
        return f"({text})" if weaker else text

    def expr(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            return "v" + node.id
        if isinstance(node, ast.Call) and ast.unparse(node) == "len(s)":
            return "Int64(vs.len)"
        if isinstance(node, ast.Subscript):
            at = node.slice
            index = self.expr(at)
            if not isinstance(at, ast.Constant):
                index = f"UnsignedWord({index})"
            read = f"v{node.value.id}[{index}]"
            return f"Int64({read})" if node.value.id == "s" else read
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return "-" + self.operand(node.operand, 7, True)
        if isinstance(node, ast.BoolOp):
            op = f" {OPS[type(node.op)]} "
            return op.join(self.operand(v, level(node), True) for v in node.values)
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left, op, right = node.left, node.ops[0], node.comparators[0]
        elif isinstance(node, ast.BinOp):
            left, op, right = node.left, node.op, node.right
        else:
            raise ValueError(ast.dump(node))
        mine = level(node)
        left, right = self.operand(left, mine, False), self.operand(right, mine, True)
        return f"{left} {OPS[type(op)]} {right}"

    def put(self, depth, line):
        self.lines.append(INDENT * depth + line)

    def statement(self, node):
        """One simple statement as text."""
        if isinstance(node, ast.Return):
            return f"return {self.expr(node.value)}"
        if ast.unparse(node) == "table = [0] * 257":
            return "let mutable vtable: [Int64; 257] = [0; 257]"
        if isinstance(node, ast.AugAssign):
            target, value = node.target, ast.BinOp(node.target, node.op, node.value)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            target, value = node.targets[0], node.value
        else:
            raise ValueError(ast.dump(node))
        text = self.expr(value)
        if isinstance(target, ast.Subscript) or target.id in self.declared:
            return f"{self.expr(target)} = {text}"
        self.declared.add(target.id)
        keyword = "let mutable" if target.id in self.mutable else "let"
        kind = "" if typed(value) else ": Int64"
        return f"{keyword} {self.expr(target)}{kind} = {text}"

    def opened(self, depth, head, nodes):
        """A block after head: on one line when it is one simple statement."""
        if len(nodes) == 1 and isinstance(nodes[0], SIMPLE):
            return self.put(depth, f"{head} {{ {self.statement(nodes[0])} }}")
        self.put(depth, f"{head} {{")
        self.block(depth + 1, nodes)
        self.put(depth, "}")

    def branch(self, depth, node):
        if not node.orelse:
            return self.opened(depth, f"if {self.expr(node.test)}", node.body)
        self.put(depth, f"if {self.expr(node.test)} {{")
        self.block(depth + 1, node.body)
        rest = node.orelse
        while len(rest) == 1 and isinstance(rest[0], ast.If) and rest[0].orelse:
            self.put(depth, f"}} else if {self.expr(rest[0].test)} {{")
            self.block(depth + 1, rest[0].body)
            rest = rest[0].orelse
        if len(rest) == 1 and isinstance(rest[0], ast.If):
            self.put(depth, f"}} else if {self.expr(rest[0].test)} {{")
            rest = rest[0].body
        else:
            self.put(depth, "} else {")
        self.block(depth + 1, rest)
        self.put(depth, "}")

    def block(self, depth, nodes):
        for node in nodes:
            if isinstance(node, ast.While):
                self.opened(depth, f"while {self.expr(node.test)}", node.body)
            elif isinstance(node, ast.If):
                self.branch(depth, node)
            else:
                self.put(depth, self.statement(node))

    def render(self, index):
        if self.numeric:
            self.put(0, f"function q{index}(vn: Int64) -> Int64 {{")
        else:
            self.put(0, f"function q{index}(vs: &Slice<UInt8>) -> Int64 effects {{ read(vs) }} {{")
        *nodes, last = self.nodes
        self.block(1, nodes)
        # `truss format` spaces a leading `-` on a tail line: `- 1`.
        tail = self.expr(last.value)
        self.put(1, "- " + tail[1:] if tail.startswith("-") else tail)
        self.put(0, "}")
        return "\n".join(self.lines)


@cache
def kernels():
    return {task: Kernel(task).render(i) for i, task in enumerate(TASKS)}


PACKAGE = """package "suite" {
    requires Process from "truss/system/process" version "1.0.0"
    requires Numbers from "truss/encoding/numbers" version "1.0.0"
    bind Process to provider "truss/system/process/system" version "1.0.0"
    bind Numbers to provider "truss/encoding/numbers/inline" version "1.0.0"
}
"""

HELPERS = """function number(text: &Slice<UInt8>) -> Int64 imports N = Numbers effects { read(text) } {
    match N.parse_decimal(text) {
        NumberParsed(value) => Int64(value),
        NumberEmpty => 0,
        NumberInvalidByte(_) => 0,
        NumberOverflow(_) => 0,
    }
}

function print(value: Int64) -> () imports N = Numbers effects { write_stdout } {
    let mutable digits: [UInt8; 20] = [0; 20]
    if value < 0 { write_byte('-') }
    let magnitude = if value < 0 { UInt64(-value) } else { UInt64(value) }
    let size = N.format_decimal(magnitude, &mutable digits)
    let mutable at: UnsignedWord = 0
    while at < UnsignedWord(size) {
        write_byte(digits[at])
        at = at + 1
    }
    write_byte('\\n')
}
"""


def driver():
    """Dispatch and main. Linux caps one argument at 131,072 bytes with its NUL
    (MAX_ARG_STRLEN), so the buffer holds any argument the program can receive."""
    arms = []
    for i, task in enumerate(TASKS):
        arg = "number(input)" if task in NUMERIC else "input"
        arms.append(f"    {'if' if i == 0 else '} else if'} k == {i} {{\n        q{i}({arg})\n")
    chain = "".join(arms)
    return f"""function answer(k: Int64, input: &Slice<UInt8>) -> Int64 effects {{ read(input) }} {{
{chain}    }} else {{
        0
    }}
}}

function main() -> UInt8 imports P = Process effects {{ host_io, write_stdout }} {{
    let mutable buffer: [UInt8; 131072] = [0; 131072]
    let count = P.argument_count()
    if count < 2 {{ return 2 }}
    let k = match P.copy_argument(1, &mutable buffer) {{
        Present(size) => number(&buffer[0..size - 1]),
        Missing => {{ return 2 }},
        Truncated => {{ return 2 }},
    }}
    let mutable index: UnsignedWord = 2
    while index < count {{
        let size = match P.copy_argument(index, &mutable buffer) {{
            Present(size) => size,
            Missing => {{ return 2 }},
            Truncated => {{ return 2 }},
        }}
        print(answer(k, &buffer[0..size - 1]))
        index = index + 1
    }}
    0
}}
"""


def files():
    text = "\n\n".join([*kernels().values(), HELPERS.rstrip("\n"), driver()])
    return {"package.truss": PACKAGE, "suite.truss": text}


def build(folder, tools):
    truss = tools / "toolchain/bin/truss"
    step([truss, "lock", "--offline", "."], cwd=folder)
    step([truss, "build", "--offline", "--locked", ".", "-o", ARTIFACT], cwd=folder)
    return [ARTIFACT]
