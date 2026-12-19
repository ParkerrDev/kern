"""Emit the shared programs as Metal short procedures with a buffered driver."""

import ast
from functools import cache

from .cases import NUMERIC, TASKS
from .emit import body

REGISTERS = "abcdefghijklmnopqrstuvwxyz"
OPS = {
    ast.Add: "+",
    ast.Sub: "-",
    ast.Mult: "*",
    ast.FloorDiv: "/",
    ast.Mod: "%",
    ast.Eq: "==",
    ast.NotEq: "!=",
    ast.Lt: "<",
    ast.Gt: ">",
    ast.LtE: "<=",
    ast.GtE: ">=",
}
# Metal's own levels: or, and, comparison, sum, product.
LEVEL = {"||": 1, "&&": 2, "+": 4, "-": 4, "*": 5, "/": 5, "%": 5}
HEAD = """task {
  buf s[256];
  buf out[4096];
  words temp[257];
  short {
"""
# One write per launch. The buffer holds every line of the largest fixture,
# and the flush keeps a longer argument list correct.
MAIN = """  }

  proc main() {
    let k = arg.i64(s, 1);
    var i = 2;
    var o = 0;
    while i < argc() {
      let z = arg(i, s);
@      out[o] = 10;
      o += 1;
      if o > len(out) - 32 {
        write(1, out, 0, o);
        o = 0;
      }
      i += 1;
    }
    write(1, out, 0, o);
    return 0;
  }
}
"""


class Kernel:
    """One tree statement becomes one statement. A tree variable takes the
    lowest free register where it is first assigned, as the language requires."""

    def __init__(self, task):
        self.nodes = body(task)
        self.live = {"n" if task in NUMERIC else "length": "a"}
        self.scopes = [[]]

    def expr(self, e, above=0):
        if isinstance(e, ast.Constant):
            return str(e.value)
        if isinstance(e, ast.Name):
            return self.live[e.id]
        if isinstance(e, ast.Call) and ast.unparse(e) == "len(s)":
            return self.live["length"]
        if isinstance(e, ast.Subscript):
            return ("s" if e.value.id == "s" else "temp") + "[" + self.expr(e.slice) + "]"
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.USub):
            # Every port writes the shared trees' negation as zero minus the operand.
            return self.binary("-", ast.Constant(0), e.operand, above)
        if isinstance(e, ast.BinOp):
            return self.binary(OPS[type(e.op)], e.left, e.right, above)
        if isinstance(e, ast.Compare) and len(e.ops) == 1:
            return self.binary(OPS[type(e.ops[0])], e.left, e.comparators[0], above)
        if isinstance(e, ast.BoolOp):
            op = "&&" if isinstance(e.op, ast.And) else "||"
            level = LEVEL[op]
            text = op.join(self.expr(v, level + 1) for v in e.values)
            return "(" + text + ")" if level < above else text
        raise ValueError(ast.dump(e))

    def binary(self, op, left, right, above):
        level = LEVEL.get(op, 3)
        text = self.expr(left, level) + op + self.expr(right, level + 1)
        return "(" + text + ")" if level < above else text

    def block(self, nodes, last=False):
        self.scopes.append([])
        rows = [self.statement(n, last and i == len(nodes) - 1) for i, n in enumerate(nodes)]
        for name in self.scopes.pop():
            del self.live[name]
        return [row for row in rows if row]

    def inner(self, nodes):
        rows = self.block(nodes)
        return rows[0] if len(rows) == 1 else "{" + " ".join(rows) + "}"

    def statement(self, n, last):
        if isinstance(n, ast.Return):
            value = self.expr(n.value)
            return value if last else "return " + value
        if isinstance(n, ast.While):
            return "while " + self.expr(n.test) + " " + self.inner(n.body)
        if isinstance(n, ast.If):
            then = self.inner(n.body)
            if not n.orelse:
                return "if " + self.expr(n.test) + " " + then
            if then[0] != "{" and self.open(n.body[0]):
                then = "{" + then + "}"
            return "if " + self.expr(n.test) + " " + then + " else " + self.inner(n.orelse)
        if isinstance(n, ast.AugAssign):
            name, value = self.live[n.target.id], self.expr(n.value)
            op = OPS[type(n.op)]
            return name + op + op if value == "1" and op in "+-" else name + op + "=" + value
        if not isinstance(n, ast.Assign) or len(n.targets) != 1:
            raise ValueError(ast.dump(n))
        target, value = n.targets[0], n.value
        if isinstance(target, ast.Subscript):
            return "temp[" + self.expr(target.slice) + "]=" + self.expr(value)
        if target.id == "table":
            # The table is the zeroed task buffer `temp`.
            return ""
        text = self.expr(value)
        if target.id not in self.live:
            self.live[target.id] = next(r for r in REGISTERS if r not in self.live.values())
            self.scopes[-1].append(target.id)
        return self.live[target.id] + "=" + text

    def open(self, n):
        """Whether an unbraced statement would capture a following else."""
        if isinstance(n, ast.If):
            return not n.orelse or (len(n.orelse) == 1 and self.open(n.orelse[0]))
        return isinstance(n, ast.While) and len(n.body) == 1 and self.open(n.body[0])

    def generate(self, i):
        return f"q{i}(a) " + " ".join(self.block(self.nodes, True))


@cache
def kernels():
    return {task: Kernel(task).generate(i) for i, task in enumerate(TASKS)}


def dispatch(low, high, pad):
    """Search the program number in halves: the task dialect has no switch."""
    if high - low <= 3:
        rows = []
        for i in range(low, high):
            value = "parse64(s, 0, z)" if list(TASKS)[i] in NUMERIC else "z"
            rows.append(f"{pad}if k == {i} {{\n{pad}  o = putnum(out, o, q{i}({value}));\n{pad}}}\n")
        return "".join(rows)
    middle = (low + high) // 2
    return (
        f"{pad}if k < {middle} {{\n{dispatch(low, middle, pad + '  ')}"
        f"{pad}}} else {{\n{dispatch(middle, high, pad + '  ')}{pad}}}\n"
    )


@cache
def source():
    lines = "".join("    " + row + "\n" for row in kernels().values())
    return HEAD + lines + MAIN.replace("@", dispatch(0, len(TASKS), "      "))
