"""MoonBit: the shared trees as Int64 functions, built with `moon build --target native --release`.

The native backend is the documented route to a standalone executable (wasm-gc
and JavaScript need a host runtime). The emitter prints exactly what `moon fmt`
prints: precedence-aware parentheses, its line breaking, `else if` chains,
`///|` before every top-level item and the final `return` as the block's value.
Int64 wraps on overflow (the backend compiles its C with -fwrapv).
"""

import ast
from functools import cache
import shutil

from .. import emit
from ..cases import NUMERIC, TASKS
from . import step

NAME = "MoonBit"
KEY = "moonbit"
NOTE = "Native release build. The default wasm-gc target needs a host runtime, so the native backend makes the standalone executable."
VERSION = "moonc 1.0.0-rc2+ca74ebe6d, moon 0.1.20261207"
SOURCE = "https://cli.moonbitlang.com/binaries/latest/moonbit-linux-x86_64.tar.gz"
# Prebuilt release: no full commit is published, so the short builds and the archive digest stand in.
REVISION = (
    "moonc v1.0.0-rc2+ca74ebe6d, moon 454d7df, archive sha256 "
    "bfc70b6806cc3f4bee8a15ef5ead4b74f152982801168cee663de4cc77d2d4ca"
)
# The core library is Apache-2.0; the prebuilt moon and moonc ship without a license file.
LICENSE = "NOASSERTION"
TOOL = "moon/bin/moon"
DIGEST = "82b2248c851c1ed56862c022da0c73a6addd11b1c5738552574ad759baf12164"
ARTIFACT = "suite"
LAUNCH = ["./suite"]
RUN_ENV = {}

OPS = {
    ast.Add: ("+", 4),
    ast.Sub: ("-", 4),
    ast.Mult: ("*", 5),
    ast.FloorDiv: ("/", 5),
    ast.Mod: ("%", 5),
    ast.Eq: ("==", 3),
    ast.NotEq: ("!=", 3),
    ast.Lt: ("<", 3),
    ast.LtE: ("<=", 3),
    ast.Gt: (">", 3),
    ast.GtE: (">=", 3),
    ast.Or: ("||", 1),
    ast.And: ("&&", 2),
}
WIDTH = 80
LINE = ("line", " ")
SOFT = ("line", "")
# moon fmt lets the " {" after a condition run past the width.
OPEN = ("open",)


def group(*docs):
    return ("group", docs)


def paren(doc):
    return group("(", ("nest", 2, (SOFT, doc)), SOFT, ")")


def wrap(doc, outer):
    return paren(doc) if outer else doc


def layout(doc, column):
    """Print a document the way moon fmt's pretty printer does, starting at column."""
    out = []
    stack = [(column, False, doc)]
    while stack:
        indent, flat, d = stack.pop()
        if d == OPEN:
            out.append(" {")
        elif isinstance(d, str):
            out.append(d)
            column += len(d)
        elif d[0] == "line":
            out.append(d[1] if flat else "\n" + " " * indent)
            column = column + len(d[1]) if flat else indent
        elif d[0] == "group":
            flat = flat or fits(WIDTH - column, [*stack, (indent, True, d)])
            stack.extend((indent, flat, c) for c in reversed(d[1]))
        elif d[0] == "nest":
            stack.extend((indent + d[1], flat, c) for c in reversed(d[2]))
        else:
            stack.extend((column, flat, c) for c in reversed(d[1]))
    return "".join(out)


def fits(width, stack):
    """Whether the rest of the current line, with the top group flat, stays inside width."""
    stack = list(stack)
    while stack and width >= 0:
        indent, flat, d = stack.pop()
        if isinstance(d, str):
            width -= len(d)
        elif d == OPEN or d[0] == "line":
            if d == OPEN or not flat:
                return True
            width -= len(d[1])
        else:
            stack.extend((indent, flat, c) for c in reversed(d[-1]))
    return width >= 0


class Kernel:
    def __init__(self, task):
        self.index = list(TASKS).index(task)
        self.task = task
        self.nodes = emit.body(task)
        self.mutated = emit.Kernel("rs", task).mutated
        self.declared = set()
        self.lines = []
        self.depth = 1

    def index_of(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value)
        return layout(self.expr(node, 7), 0) + ".to_int()"

    def expr(self, node, outer=0, wide=False):
        """Document for node inside an operator of precedence outer; wide marks Int64 literals."""
        if isinstance(node, ast.Constant):
            return f"{node.value}L" if wide else str(node.value)
        if isinstance(node, ast.Name):
            return "v" + node.id
        if isinstance(node, ast.Call):
            return "vs.length().to_int64()"
        if isinstance(node, ast.Subscript):
            if node.value.id == "table":
                return f"vtable[{self.index_of(node.slice)}]"
            return f"vs[{self.index_of(node.slice)}].to_int64()"
        if isinstance(node, ast.UnaryOp):
            return wrap(group("-", self.expr(node.operand, 6, wide)), outer > 6)
        if isinstance(node, ast.BoolOp):
            op, prec = OPS[type(node.op)]
            # moon fmt brackets && inside ||, so any other boolean operator is bracketed.
            docs = [self.expr(v, 0 if same(v, node) else 3) for v in node.values]
            return wrap(group(*join(docs, op)), outer > prec)
        if isinstance(node, ast.Compare):
            op, prec = OPS[type(node.ops[0])]
            docs = [self.expr(node.left, prec + 1), self.expr(node.comparators[0], prec + 1)]
            return wrap(group(*join(docs, op)), outer > prec)
        prec = OPS[type(node.op)][1]
        return wrap(group(*self.chain(node, wide)), outer > prec)

    def chain(self, node, wide):
        """Operands and operators of a left-nested run of one precedence level."""
        op, prec = OPS[type(node.op)]
        left = node.left
        if isinstance(left, ast.BinOp) and OPS[type(left.op)][1] == prec:
            docs = self.chain(left, wide)
        else:
            docs = [self.expr(left, prec, wide)]
        return [*docs, f" {op}", LINE, self.expr(node.right, prec + 1, wide)]

    def put(self, *docs):
        """One statement: continuation lines indent two more, as moon fmt does."""
        column = 2 * self.depth
        self.lines.append(" " * column + layout(("nest", 2, docs), column))

    def assign(self, target, op, value):
        if isinstance(target, ast.Subscript):
            return self.put(self.expr(target), op, value)
        if target.id in self.declared:
            return self.put(f"v{target.id}", op, value)
        self.declared.add(target.id)
        keyword = "let mut" if target.id in self.mutated else "let"
        self.put(f"{keyword} v{target.id}", op, value)

    def statement(self, node, last):
        if isinstance(node, ast.Return):
            return self.put("" if last else "return ", self.expr(node.value))
        if isinstance(node, ast.Assign):
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id == "table":
                return self.put("let vtable = FixedArray::make(257, 0L)")
            wide = isinstance(target, ast.Name) and target.id not in self.declared
            return self.assign(target, " = ", self.expr(node.value, 0, wide and constant(node.value)))
        if isinstance(node, ast.AugAssign):
            op = OPS[type(node.op)][0]
            return self.assign(node.target, f" {op}= ", self.expr(node.value))
        if isinstance(node, ast.While):
            # moon fmt lines a broken loop condition up after "while ".
            self.put("while ", ("align", (self.expr(node.test),)), OPEN)
            self.block(node.body)
            return self.put("}")
        self.branch(node)
        self.put("}")

    def branch(self, node, key="if "):
        self.put(key, self.expr(node.test), OPEN)
        self.block(node.body)
        rest = node.orelse
        if len(rest) == 1 and isinstance(rest[0], ast.If):
            return self.branch(rest[0], "} else if ")
        if rest:
            self.put("} else {")
            self.block(rest)

    def block(self, nodes, top=False):
        self.depth += 0 if top else 1
        for i, node in enumerate(nodes):
            self.statement(node, top and i == len(nodes) - 1)
        self.depth -= 0 if top else 1

    def render(self):
        arg = "vn : Int64" if self.task in NUMERIC else "vs : String"
        self.block(self.nodes, top=True)
        return "\n".join([f"fn q{self.index}({arg}) -> Int64 {{", *self.lines, "}"])


def join(docs, op):
    out = [docs[0]]
    for doc in docs[1:]:
        out += [f" {op}", LINE, doc]
    return out


def same(child, parent):
    return isinstance(child, ast.BoolOp) and type(child.op) is type(parent.op)


def constant(node):
    return all(not isinstance(n, (ast.Name, ast.Subscript, ast.Call)) for n in ast.walk(node))


@cache
def kernels():
    return {task: Kernel(task).render() for task in TASKS}


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        arg = "@string.parse_int64(a)" if task in NUMERIC else "a"
        arms.append(f"        {i} => q{i}({arg})")
    return "\n".join(
        [
            "fn main raise {",
            "  let argv = @env.args()",
            "  let k = @string.parse_int(argv[1])",
            "  for a in argv[2:] {",
            "    println(",
            "      match k {",
            *arms,
            "        _ => -1",
            "      },",
            "    )",
            "  }",
            "}",
        ]
    )


MOD = 'name = "metal/suite"\n'
PKG = """import {
  "moonbitlang/core/env",
  "moonbitlang/core/string",
}

pkgtype(kind: "executable")
"""


def files():
    items = [*kernels().values(), driver()]
    return {
        "moon.mod": MOD,
        "moon.pkg": PKG,
        "main.mbt": "".join(f"///|\n{item}\n\n" for item in items)[:-1],
    }


def build(folder, tools):
    home = tools / "moon"
    env = {"MOON_HOME": str(home), "PATH": f"{home / 'bin'}:/usr/bin:/bin"}
    step([home / "bin/moon", "build", "--target", "native", "--release"], cwd=folder, env=env)
    shutil.copyfile(folder / "_build/native/release/build/suite.exe", folder / "suite")
    (folder / "suite").chmod(0o755)
    return ["suite"]
