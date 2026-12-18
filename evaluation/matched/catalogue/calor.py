"""Calor: the shared trees as one Calor module, compiled to C# and built like the C# entry.

Calor (.calr) transpiles to C#. The emitter prints `long` locals (`let` when
assigned once, `var` otherwise, `set` for updates), C# precedence with minimal
parentheses, `else if` chains, and the string byte as `(long)vs[(int)vi]`, the
C# entry's form. `calor format --check` and `calor lint --check` accept the
output unchanged. `s.Length` is O(1), so it is inlined. Functions that use the
table declare the `alloc,mut` effects the compiler requires. The compiler wraps
+ - * and casts in `checked`, so overflow traps, Calor's default. The dispatch is
a `match`, as the reference asks for three or more constants. The C# builds with
the C# entry's net10.0 project and the .NET entries' flags, and launches on the
same private .NET 10 runtime as those entries.
"""

import ast
import os
import shutil
from functools import cache

from .. import emit
from ..build import PROJECT
from ..cases import NUMERIC, TASKS
from . import step

NAME = "Calor"
KEY = "calor"
NOTE = "Transpiled to C# and built like the C# entry. Calor wraps arithmetic in checked, so overflow traps."
VERSION = "0.34.0"
SOURCE = "https://github.com/juanmicrosoft/calor"
REVISION = "d839bb2ce772074e3eed7565766631ed0a884ace"
LICENSE = "Apache-2.0"
TOOL = "calor"
DIGEST = "cc7e35f98dacec9d43148806b9f6190f821ae43c86dca0ef8de81341effce766"
ARTIFACT = "out/Suite.dll"
LAUNCH = ["dotnet", "out/Suite.dll"]
RUN_ENV = {}
# The study's .NET entries launch on the `dotnet` first on PATH, a .NET 10
# runtime. MATCHED_DOTNET_SDK may name another `dotnet` with an SDK that
# builds the net10.0 project when that runtime ships none.
SDK = os.environ.get("MATCHED_DOTNET_SDK", "dotnet")

OPS = {
    ast.Mult: ("*", 12),
    ast.FloorDiv: ("/", 12),
    ast.Mod: ("%", 12),
    ast.Add: ("+", 11),
    ast.Sub: ("-", 11),
    ast.Lt: ("<", 9),
    ast.LtE: ("<=", 9),
    ast.Gt: (">", 9),
    ast.GtE: (">=", 9),
    ast.Eq: ("==", 8),
    ast.NotEq: ("!=", 8),
    ast.And: ("&&", 4),
    ast.Or: ("||", 3),
}
ATOM = 20
UNARY = 13


def infix(op, left, right):
    """Join two operands; operators of equal precedence group to the left."""
    sign, prec = OPS[op]
    a = left[0] if left[1] >= prec else f"({left[0]})"
    b = right[0] if right[1] > prec else f"({right[0]})"
    return f"{a} {sign} {b}", prec


class Kernel:
    def __init__(self, task):
        self.task = task
        self.lines = []
        self.declared = set()
        self.mutated = emit.Kernel("cs", task).mutated

    def expr(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value), ATOM
        if isinstance(node, ast.Name):
            return "v" + node.id, ATOM
        if isinstance(node, ast.Call) and ast.unparse(node) == "len(s)":
            return "vs.Length", ATOM
        if isinstance(node, ast.Subscript):
            at, prec = self.expr(node.slice)
            if node.value.id == "table":
                return f"vtable[{at}]", ATOM
            return f"(long)vs[(int){at if prec == ATOM else f'({at})'}]", UNARY
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            text, prec = self.expr(node.operand)
            return ("-" + text if prec >= UNARY else f"-({text})"), UNARY
        if isinstance(node, ast.BinOp):
            return infix(type(node.op), self.expr(node.left), self.expr(node.right))
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            return infix(type(node.ops[0]), self.expr(node.left), self.expr(node.comparators[0]))
        if isinstance(node, ast.BoolOp):
            out = self.expr(node.values[0])
            for value in node.values[1:]:
                out = infix(type(node.op), out, self.expr(value))
            return out
        raise ValueError(ast.dump(node))

    def put(self, depth, text):
        self.lines.append("  " * depth + text)

    def assign(self, depth, target, value):
        if isinstance(target, ast.Subscript):
            self.put(depth, f"set vtable[{self.expr(target.slice)[0]}] {value}")
        elif target.id in self.declared:
            self.put(depth, f"set v{target.id} {value}")
        else:
            self.declared.add(target.id)
            word = "var" if target.id in self.mutated else "let"
            self.put(depth, f"{word} long:v{target.id} = {value}")

    def block(self, depth, statements):
        for st in statements:
            if isinstance(st, ast.Return):
                self.put(depth, f"return {self.expr(st.value)[0]}")
            elif isinstance(st, ast.Assign) and ast.unparse(st.targets[0]) == "table":
                if ast.unparse(st.value) != "[0] * 257":
                    raise ValueError(ast.unparse(st))
                self.put(depth, "let long[]:vtable = new long[257]")
            elif isinstance(st, ast.Assign):
                self.assign(depth, st.targets[0], self.expr(st.value)[0])
            elif isinstance(st, ast.AugAssign):
                value = infix(type(st.op), self.expr(st.target), self.expr(st.value))[0]
                self.assign(depth, st.target, value)
            elif isinstance(st, ast.While):
                self.put(depth, f"while {self.expr(st.test)[0]}")
                self.block(depth + 1, st.body)
            elif isinstance(st, ast.If):
                self.branch(depth, st, "if")
            else:
                raise ValueError(ast.dump(st))

    def branch(self, depth, st, key):
        """An if, with an else holding only an if written as `else if` (Calor0100)."""
        self.put(depth, f"{key} {self.expr(st.test)[0]}")
        self.block(depth + 1, st.body)
        if len(st.orelse) == 1 and isinstance(st.orelse[0], ast.If):
            self.branch(depth, st.orelse[0], "else if")
        elif st.orelse:
            self.put(depth, "else")
            self.block(depth + 1, st.orelse)

    def render(self):
        name = "q" + str(list(TASKS).index(self.task))
        param = "long:vn" if self.task in NUMERIC else "string:vs"
        tree = emit.body(self.task)
        table = any(isinstance(n, ast.Name) and n.id == "table" for st in tree for n in ast.walk(st))
        self.block(2, tree)
        effects = "! alloc,mut" if table else "!"
        return "\n".join([f"  func {name} ({param}) → long", f"    {effects}", *self.lines])


@cache
def kernels():
    return {t: Kernel(t).render() for t in TASKS}


def dispatch():
    arms = []
    for i, t in enumerate(TASKS):
        arg = "long.Parse(a)" if t in NUMERIC else "a"
        arms.append(f"      case {i} → q{i}({arg})")
    head = ["  func Run (long:k, string:a) → long", "    ! alloc,mut", "    return match k"]
    return "\n".join([*head, *arms, "      case _ → 0"])


MAIN = """  func Main (string[]:args) → void
    ! cw,alloc,mut
    let long:k = long.Parse(args[0])
    for i from 1 to args.Length - 1
      Console.WriteLine(Run(k, args[i]))"""


def files():
    parts = ["module Suite Suite", *kernels().values(), dispatch(), MAIN]
    return {
        "suite.calr": "\n\n".join(parts) + "\n",
        "Suite.csproj": PROJECT,
    }


def build(folder, tools):
    """Compile Calor to C#, then the C# entry's `dotnet build -c Release`."""
    step([tools / TOOL, "--input", "suite.calr", "--output", "Suite.g.cs"], cwd=folder)
    step([SDK, "build", "-c", "Release", "-o", "out", "--nologo",
          "-p:UseSharedCompilation=false", "-p:NuGetAudit=false"], cwd=folder)
    return [shutil.which("dotnet"), ARTIFACT]
