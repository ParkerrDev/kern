"""Modula-9 (m9c): each shared tree as an M9 procedure, built by m9c into C11 at its default -O2 -flto.

Integers are I64, which traps on overflow (Overflow), and an array index is
bounds checked: both are M9 semantics with no switch. Bytes of the argument
come from Text.BAt and its O(1) length from Text.BLen, the library's byte view
of a string. The table is a frame ARRAY 257 OF I64, which M9 defines to start
at zero, so its declaration stands for the tree's `table = [0] * 257`.
The text is a fixpoint of m9fmt, the formatter built from the toolchain's
corpus/M9fmt.m9.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "Modula-9"
KEY = "modula9"
NOTE = "Compiles to C11 at -O2 with LTO. Overflow traps and every index is checked, with no switch for either."
VERSION = "0.31.0"
SOURCE = "https://github.com/atverm/m9c"
REVISION = "9a353ca452aec21087426df66050c447d0d92803"
LICENSE = "GPL-3.0-or-later WITH Classpath-exception-2.0"
TOOL = "out/m9c"
DIGEST = "ef3c7ec3c4160f60f4a489977709f4dc7b26f6bb9dfdf79301bba7ec1e5d9de7"
ARTIFACT = "suite"
LAUNCH = ["./suite"]
RUN_ENV = {}

BINARY = {
    ast.Add: ("+", 4),
    ast.Sub: ("-", 4),
    ast.Mult: ("*", 5),
    ast.FloorDiv: ("DIV", 5),
    ast.Mod: ("MOD", 5),
}
RELATION = {ast.Eq: "=", ast.NotEq: "#", ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}
LOGIC = {ast.Or: ("OR", 1), ast.And: ("AND", 2)}


def expr(node, need=0):
    """M9 text for one expression, parenthesised only where M9's precedence needs it."""
    text, prec = term(node)
    return f"({text})" if prec < need else text


def term(node):
    if isinstance(node, ast.Constant):
        return str(node.value), 9
    if isinstance(node, ast.Name):
        return "v" + node.id, 9
    if isinstance(node, ast.Call) and ast.unparse(node) == "len(s)":
        return "Text.BLen (vs)", 9
    if isinstance(node, ast.Subscript):
        index = expr(node.slice)
        if node.value.id == "table":
            return f"vtable[{index}]", 9
        return f"I64 (Text.BAt (vs, {index}))", 9
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return "-" + expr(node.operand, 5), 4
    if isinstance(node, ast.BinOp):
        op, prec = BINARY[type(node.op)]
        return f"{expr(node.left, prec)} {op} {expr(node.right, prec + 1)}", prec
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        op = RELATION[type(node.ops[0])]
        return f"{expr(node.left, 4)} {op} {expr(node.comparators[0], 4)}", 3
    if isinstance(node, ast.BoolOp):
        op, prec = LOGIC[type(node.op)]
        first, *rest = node.values
        return f" {op} ".join([expr(first, prec), *(expr(v, prec + 1) for v in rest)]), prec
    raise ValueError(ast.dump(node))


def zeroed(st):
    return isinstance(st, ast.Assign) and ast.unparse(st) == "table = [0] * 257"


def block(statements, depth):
    """Statements separated by ' ;', the last one bare, as M9 writes a sequence."""
    lines = []
    kept = [s for s in statements if not zeroed(s)]
    for k, st in enumerate(kept):
        part = statement(st, depth)
        if k < len(kept) - 1:
            part[-1] += " ;"
        lines += part
    return lines


def statement(st, depth):
    pad = "  " * depth
    if isinstance(st, ast.Return):
        return [f"{pad}RETURN {expr(st.value)}"]
    if isinstance(st, ast.Assign):
        return [f"{pad}{expr(st.targets[0])} := {expr(st.value)}"]
    if isinstance(st, ast.AugAssign):
        value = ast.BinOp(st.target, st.op, st.value)
        return [f"{pad}{expr(st.target)} := {expr(value)}"]
    if isinstance(st, ast.While):
        return [f"{pad}WHILE {expr(st.test)} DO", *block(st.body, depth + 1), f"{pad}END"]
    if isinstance(st, ast.If):
        lines = [f"{pad}IF {expr(st.test)} THEN", *block(st.body, depth + 1)]
        orelse = st.orelse
        while len(orelse) == 1 and isinstance(orelse[0], ast.If):
            lines += [f"{pad}ELSIF {expr(orelse[0].test)} THEN", *block(orelse[0].body, depth + 1)]
            orelse = orelse[0].orelse
        if orelse:
            lines += [f"{pad}ELSE", *block(orelse, depth + 1)]
        return [*lines, f"{pad}END"]
    raise ValueError(ast.dump(st))


def kernel(task):
    name = f"q{list(TASKS).index(task)}"
    nodes = body(task)
    names = {}
    for st in nodes:
        for n in ast.walk(st):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id != "table":
                names.setdefault("v" + n.id)
    param = "vn: I64" if task in NUMERIC else "RO vs: STR"
    declared = [f"  {', '.join(names)} : I64 ;"] if names else []
    if any(zeroed(st) for st in nodes):
        declared.append("  vtable : ARRAY 257 OF I64 ;")
    head = [f"PROCEDURE {name} ({param}) : I64 ="]
    if declared:
        head += ["VAR", *declared]
    return "\n".join([*head, "BEGIN", *block(nodes, 1), f"END {name} ;"])


@cache
def kernels():
    return {task: kernel(task) for task in TASKS}


def dispatch():
    arms = []
    for i, task in enumerate(TASKS):
        arg = "Io.ParseI64 (a)" if task in NUMERIC else "a"
        arms.append(f"  | {i} :\n      RETURN q{i} ({arg})")
    return "\n".join(arms)


DRIVER = """PROCEDURE Answer (k: I64 ; RO a: STR) : I64
  RAISES ValueRange =
BEGIN
  CASE k OF
ARMS
  ELSE
      RAISE ValueRange
  END
END Answer ;

VAR
  pool : POOL ;
  k, i : I64 ;

BEGIN
  k := Io.ParseI64 (Io.Arg (pool, 1)) ;
  FOR i := 2 TO Io.ArgCount () - 1 DO
    Io.WriteI64 (Answer (k, Io.Arg (pool, i))) ;
    Io.WriteLine ('')
  END
EXCEPT
| ValueRange :
    Io.ErrLine ('suite: bad argument') ;
    Io.Halt (2)
| IndexError :
    Io.ErrLine ('suite: missing argument') ;
    Io.Halt (2)
END Suite.
"""


def files():
    text = "\n\n".join(
        [
            "MODULE Suite ;",
            "(* suite k a1 a2 ... prints kernel k's answer for each argument, one per line. *)\nIMPORT Io, Text ;",
            *kernels().values(),
            DRIVER.replace("ARMS", dispatch()),
        ]
    )
    return {"Suite.m9": text}


def build(folder, tools):
    """m9c --make compiles Io, Text and DynStr beside the program, then links it with its defaults."""
    env = {"M9LIBRARY": str(tools / "corpus"), "M9RUNTIME": str(tools / "runtime")}
    step([tools / TOOL, "--make", "-o", ARTIFACT, "Suite.m9"], cwd=folder, env=env)
    return [ARTIFACT]
