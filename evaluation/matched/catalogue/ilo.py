"""ilo: the shared trees as ilo functions in prefix notation, run by `ilo run` on its bytecode VM.

ilo has while loops (`wh`), rebinding, braced conditionals and `ret`, so each
tree maps statement for statement. `if` is the braced conditional `test{...}`,
with a second brace block for `else`. A lone `if test: return e` at the top of
a kernel is the documented braceless guard `test e`, unless `e` is a call
(guards cannot hold one); inside loops and branches it is `test{ret e}`, as
the spec advises (a braceless guard at the end of a block also draws the
ILO-T047 warning). The final `return` is the body's last expression.
Augmented assignments are spelled out, since `+=` appends to a list. `&` and
`|` short-circuit, as C does.

Every number is an f64: `+ - *` and comparisons are float operations, `%` is
`mod` (C's truncating remainder) and `//` is `flr /a b`, the floor of the
float quotient. Integers are exact up to 2^53. A text has no byte read: byte
i is `ord at vs i`, the code point of the i-th character (`at` walks the
characters, O(i)), and `len` gives the byte length in O(1), inlined. The
table is `rep 257 0`, read with `at` and written with `lst`, which returns a
new list (lists are immutable).

The layout is the canonical dense format `ilo FILE --dense` prints, one line
per function, and the build checks every kernel against it. Where that output
does not parse, the emitter departs from it as little as it can: `8 - x`
after an operand is `- 8 x` (the formatter's `-8 x` lexes as a literal), a
subtraction whose left operand is another subtraction is `-(-a b) c` (the
formatter's `--a b c` starts a comment), and the numeric arms of the dispatch
are `q0 (num!! a)` (the formatter's `q0 num!! a` is a parse error).

`ilo FILE a b` binds each argument to one parameter of `main`, so `main` has a
fixed arity and cannot take k plus N inputs. The arguments therefore arrive on
stdin (INPUT = "stdin"), read with `rdinl`. The default route is the bytecode
VM; `ilo build` (AOT) cannot compile `lst` (unsupported opcode 110). After a
run ilo prints style hints on stderr (`-+a b c` reads as `(a+b)-c`), so the
launch passes the documented `--no-hints`.
"""

import ast
from functools import cache
import re

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "ilo"
KEY = "ilo"
NOTE = "Runs on ilo's default bytecode VM and reads its inputs on stdin, since arguments bind one to one to main's parameters. Numbers are f64, exact here because no value passes 2^53."
NOTE = "Bytecode VM. Every number is an f64, exact here because no value passes 2^53."
VERSION = "26.5.0"
SOURCE = "https://github.com/ilo-lang/ilo"
REVISION = "d3562422114a5824f96ccd474f64391b79ff4674"
LICENSE = "MIT"
TOOL = "ilo"
DIGEST = "0004b4bcd901ce3dd5ab26b984d9765d37c71661f6913aa84926acb70b2016b6"
ARTIFACT = "suite.ilo"
LAUNCH = ["{tools}/ilo", "run", "--no-hints", "suite.ilo"]
RUN_ENV = {}
INPUT = "stdin"

OPS = {
    ast.Add: "+",
    ast.Sub: "-",
    ast.Mult: "*",
    ast.Eq: "=",
    ast.NotEq: "!=",
    ast.Lt: "<",
    ast.LtE: "<=",
    ast.Gt: ">",
    ast.GtE: ">=",
    ast.And: "&",
    ast.Or: "|",
}
CALLS = (ast.Call, ast.Subscript)
SPACED = re.compile(r"- (?=[-\d])")


def calls(node):
    """Does this value render as a builtin call (`len`, `at`, `mod`, `flr`)?"""
    if isinstance(node, CALLS):
        return True
    return isinstance(node, ast.BinOp) and isinstance(node.op, ast.FloorDiv | ast.Mod)


def prefix(op, left, right, split):
    """`op` applied to two operands. `split` says the text follows `;`, `=`, `{` or
    `-`, where the lexer splits a leading `-8` into an operator and a literal."""
    a = expr(left, op == "-")
    if op == "-" and a[:1] == "-":
        return f"-({a}) {expr(right)}"
    if op == "-" and a[:1].isdigit() and not split:
        return f"- {a} {expr(right)}"
    return f"{op}{a} {expr(right)}"


def expr(node, split=False):
    if isinstance(node, ast.Constant):
        return str(node.value)
    if isinstance(node, ast.Name):
        return "v" + node.id
    if isinstance(node, ast.Call):
        return "len vs"
    if isinstance(node, ast.Subscript):
        read = f"at v{node.value.id} {expr(node.slice)}"
        return "ord " + read if node.value.id == "s" else read
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        if isinstance(node.operand, ast.Constant) and not split:
            return f"-{node.operand.value}"
        return "- " + expr(node.operand)
    if isinstance(node, ast.BoolOp):
        *init, out = node.values
        for part in reversed(init):
            out = ast.BinOp(part, node.op, out)
        return prefix(OPS[type(node.op)], out.left, out.right, split)
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        left, op, right = node.left, node.ops[0], node.comparators[0]
    elif isinstance(node, ast.BinOp):
        left, op, right = node.left, node.op, node.right
    else:
        raise ValueError(ast.dump(node))
    if isinstance(op, ast.FloorDiv):
        return "flr " + prefix("/", left, right, False)
    if isinstance(op, ast.Mod):
        return f"mod {expr(left)} {expr(right)}"
    return prefix(OPS[type(op)], left, right, split)


def assign(st):
    place = st.target if isinstance(st, ast.AugAssign) else st.targets[0]
    if ast.unparse(st) == "table = [0] * 257":
        return "vtable=rep 257 0"
    value = ast.BinOp(place, st.op, st.value) if isinstance(st, ast.AugAssign) else st.value
    if isinstance(place, ast.Subscript):
        name = "v" + place.value.id
        return f"{name}=lst {name} {expr(place.slice)} {expr(value)}"
    return f"v{place.id}={expr(value, True)}"


def branch(st, top):
    """`if`: a braceless guard for a lone top-level `return`, else braced blocks."""
    test = expr(st.test)
    lone = not st.orelse and len(st.body) == 1 and isinstance(st.body[0], ast.Return)
    if lone and top and not calls(st.body[0].value):
        return f"{test} {expr(st.body[0].value)}"
    text = f"{test}{{{block(st.body, False)}}}"
    return text + f"{{{block(st.orelse, False)}}}" if st.orelse else text


def block(statements, top):
    """Statements joined by `;`; at the top the final `return` is the last expression."""
    if top and not isinstance(statements[-1], ast.Return):
        raise ValueError("a kernel must end in a return")
    out = []
    for i, st in enumerate(statements):
        if isinstance(st, ast.Return) and top and i == len(statements) - 1:
            out.append(expr(st.value, True))
        elif isinstance(st, ast.Return):
            out.append(f"ret {expr(st.value)}")
        elif isinstance(st, ast.While):
            out.append(f"wh {expr(st.test)}{{{block(st.body, False)}}}")
        elif isinstance(st, ast.If):
            out.append(branch(st, top))
        else:
            out.append(assign(st))
    return ";".join(out)


@cache
def kernels():
    out = {}
    for i, task in enumerate(TASKS):
        param = "vn:n" if task in NUMERIC else "vs:t"
        out[task] = f"q{i} {param}>n;{block(body(task), True)}"
    return out


def driver():
    arms = [f"{i}:q{i} (num!! a)" if t in NUMERIC else f"{i}:q{i} a" for i, t in enumerate(TASKS)]
    return "\n".join(
        [
            f"answer k:n a:t>n;?k{{{';'.join(arms)};_:0}}",
            "main>_;ls=rdinl!!();k=num!! hd ls;@a tl ls{prnt answer k a}",
        ]
    )


def files():
    return {ARTIFACT: "\n".join([*kernels().values(), driver()]) + "\n"}


def plain(line):
    """Drop the spaces and parentheses the formatter omits where its output does not parse."""
    return SPACED.sub("-", line.replace("(", "").replace(")", ""))


def build(folder, tools):
    """Verify the program and check every kernel against the dense formatter."""
    ilo = tools / TOOL
    step([ilo, "check", ARTIFACT], cwd=folder)
    dense = {plain(line) for line in step([ilo, ARTIFACT, "--dense"], cwd=folder).splitlines()}
    for task, kernel in kernels().items():
        if plain(kernel) not in dense:
            raise RuntimeError(f"{task} differs from `ilo --dense`: {kernel}")
    return [str(ilo), "run", "--no-hints", ARTIFACT]
