"""Hot: the shared trees as tail-recursive Hot functions, run by `hot run` on its VM and JIT.

Hot has no loops, no infix operators, no mutation and no process arguments.
Each `while` becomes a `fn cond` whose first arm runs the body and calls the
function again, and whose default arm returns the values the rest of the kernel
reads. Hot eliminates only self tail calls (other calls stop at a depth of
4096), so a loop function returns to its caller instead of calling the rest of
the block: one Int when a single value is live afterwards, otherwise a Map of
the live values, or `{early: answer}` when a `return` inside the loop fired.
An assignment is a new binding of the same name (Hot's shadowing), an `if`
whose arms are single expressions is the lazy `if()`, otherwise a `cond` flow
whose arms each carry the rest of the block, and `if test: x = value` is
`x if(test, value, x)`. `and()` and `or()` short-circuit when called directly,
as C does. Arithmetic is `add`, `sub`, `mul`, `mod` (C's truncated remainder)
and `Int(div(a, b))`: `div` gives the exact Dec quotient and `Int` truncates it,
as C does. Int is 64-bit and overflow halts.

The string is turned into `Bytes` once per call (O(1) `length`, byte reads give
Ints). The table is a `Vec` of 257 zeros, written by Hot's deep-path assignment
`table[i] value`, which builds an updated copy; a bracket takes only a bare
name or a literal, so a computed index is bound to a name for a write and read
with `get`. Layout follows the official examples (4 spaces, one-line arms where
they fit); `hot fmt` changes only blank lines and leaves this text as is.

`hot run FILE` passes no arguments to the program and hot-std has no stdin
reader, so the arguments arrive in MATCHED_ARGS (INPUT = "env"), read with
`::hot::env/get` and split on newlines.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from ..functional import live, writes
from . import step

NAME = "Hot"
KEY = "hot"
NOTE = "Bytecode VM with a JIT. Reads its inputs from MATCHED_ARGS, because hot run passes no arguments and has no stdin reader."
VERSION = "3.0.24"
SOURCE = "https://github.com/hot-dev/hot"
REVISION = "991d0cd1815b7c63dfe5cf63d575187247f4cbad"
LICENSE = "Apache-2.0"
TOOL = "hot"
DIGEST = "ee6cce8e39c02436aa344d4824ea9be6994d584cdfb3285daa479ff6f27fec40"
ARTIFACT = "suite.hot"
LAUNCH = ["{tools}/hot", "run", "suite.hot"]
RUN_ENV = {}
INPUT = "env"

INDENT = "    "
CALLS = {
    ast.Add: "add",
    ast.Sub: "sub",
    ast.Mult: "mul",
    ast.Mod: "mod",
    ast.Eq: "eq",
    ast.NotEq: "ne",
    ast.Lt: "lt",
    ast.LtE: "lte",
    ast.Gt: "gt",
    ast.GtE: "gte",
    ast.And: "and",
    ast.Or: "or",
}


def nest(lines):
    return [INDENT + line for line in lines]


def arm(head, lines):
    if len(lines) == 1:
        return [f"{head}=> {{ {lines[0]} }}"]
    return [f"{head}=> {{", *nest(lines), "}"]


def typ(name):
    return {"s": "Bytes", "table": "Vec"}.get(name, "Int")


def target(st):
    return st.target if isinstance(st, ast.AugAssign) else st.targets[0]


class Kernel:
    def __init__(self, task):
        self.name = f"q{list(TASKS).index(task)}"
        self.nodes = body(task)
        self.arg = "n" if task in NUMERIC else "s"
        self.helpers = []
        self.serial = 0

    def fresh(self, base):
        self.serial += 1
        return f"{base}{self.serial}"

    def expr(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            return "v" + node.id
        if isinstance(node, ast.Call):
            return f"length({self.expr(node.args[0])})"
        if isinstance(node, ast.Subscript):
            place, index = self.expr(node.value), node.slice
            if isinstance(index, ast.Name | ast.Constant):
                return f"{place}[{self.expr(index)}]"
            return f"get({place}, {self.expr(index)})"
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            if isinstance(node.operand, ast.Constant):
                return "-" + self.expr(node.operand)
            return f"sub(0, {self.expr(node.operand)})"
        if isinstance(node, ast.BoolOp):
            op, parts = node.op, node.values
        elif isinstance(node, ast.Compare) and len(node.ops) == 1:
            op, parts = node.ops[0], [node.left, node.comparators[0]]
        elif isinstance(node, ast.BinOp):
            op, parts = node.op, [node.left, node.right]
        else:
            raise ValueError(ast.dump(node))
        args = ", ".join(map(self.expr, parts))
        if isinstance(op, ast.FloorDiv):
            return f"Int(div({args}))"
        return f"{CALLS[type(op)]}({args})"

    def branch(self, test, yes, no):
        if len(yes) == 1 and len(no) == 1:
            return [f"if({test}, {yes[0]}, {no[0]})"]
        return ["cond {", *nest(arm(test + " ", yes) + arm("", no)), "}"]

    def value(self, st):
        """The text of the value an assignment stores."""
        node = st.value
        if isinstance(st, ast.AugAssign):
            node = ast.BinOp(target(st), st.op, st.value)
        if ast.unparse(st) == "table = [0] * 257":
            return "map(range(257), (i) { 0 })"
        return self.expr(node)

    def assign(self, st, rest, defined, end, parent):
        place, value = target(st), self.value(st)
        if isinstance(place, ast.Name):
            line = [f"v{place.id} {value}"]
            return line + self.block(rest, defined | {place.id}, end, parent)
        lines, key = [], self.expr(place.slice)
        if not isinstance(place.slice, ast.Name | ast.Constant):
            name = self.fresh("i")
            lines.append(f"{name} {key}")
            key = name
        lines.append(f"v{place.value.id}[{key}] {value}")
        return lines + self.block(rest, defined, end, parent)

    def loop(self, node, rest, defined, end, parent):
        key = self.fresh(self.name + "l")
        outputs = sorted(writes(node.body) & live(rest, end.live))
        args = sorted(defined & live([node], outputs))
        early = any(isinstance(n, ast.Return) for n in ast.walk(node))
        single = len(outputs) == 1 and not early

        def exit_loop(answer=None):
            if single:
                return ["v" + outputs[0]]
            if answer is not None:
                return [f"{{early: {answer}}}"]
            fields = ", ".join("v" + n for n in outputs)
            return ["{" + fields + ("," if len(outputs) == 1 else "") + "}"]

        def again(_):
            return [f"{key}({', '.join('v' + n for n in args)})"]

        again.live = set(args)
        slot = len(self.helpers)
        self.helpers.append(None)
        step = self.block(node.body, set(args), again, exit_loop)
        signature = ", ".join(f"v{n}: {typ(n)}" for n in args)
        result = typ(outputs[0]) if single else "Map"
        lines = arm(self.expr(node.test) + " ", step) + arm("", exit_loop())
        self.helpers[slot] = "\n".join([f"{key} fn cond ({signature}): {result} {{", *nest(lines), "}"])
        call = again(None)[0]
        if single:
            return [f"v{outputs[0]} {call}", *self.block(rest, defined | set(outputs), end, parent)]
        tmp = self.fresh("r")
        later = [f"v{n} {tmp}.v{n}" for n in outputs]
        later += self.block(rest, defined | set(outputs), end, parent)
        if early:
            later = self.branch(f"is-some({tmp}.early)", parent(f"{tmp}.early"), later)
        return [f"{tmp} {call}", *later]

    def block(self, statements, defined, end, parent):
        if not statements:
            return end(defined)
        st, *rest = statements
        if isinstance(st, ast.Return):
            return parent(self.expr(st.value))
        if isinstance(st, ast.While):
            return self.loop(st, rest, defined, end, parent)
        if isinstance(st, ast.If):
            test = self.expr(st.test)
            only = st.body[0] if len(st.body) == 1 and not st.orelse else None
            if (
                isinstance(only, ast.Assign | ast.AugAssign)
                and isinstance(target(only), ast.Name)
                and target(only).id in defined
            ):
                name = "v" + target(only).id
                line = f"{name} if({test}, {self.value(only)}, {name})"
                return [line, *self.block(rest, defined, end, parent)]
            yes = self.block(st.body + rest, defined, end, parent)
            no = self.block(st.orelse + rest, defined, end, parent)
            return self.branch(test, yes, no)
        return self.assign(st, rest, defined, end, parent)

    def render(self):
        def missing(_):
            raise ValueError("a tree must end in a return")

        missing.live = set()
        head = [] if self.arg == "n" else ["vs Bytes(vs)"]
        lines = head + self.block(self.nodes, {self.arg}, missing, lambda value: [value])
        signature = "vn: Int" if self.arg == "n" else "vs: Str"
        kernel = "\n".join([f"{self.name} fn ({signature}): Int {{", *nest(lines), "}"])
        return "\n\n".join([*self.helpers, kernel])


@cache
def kernels():
    return {task: Kernel(task).render() for task in TASKS}


DRIVER = """answer fn (k: Int, a: Str): Int {
    match k {
ARMS
        => { 0 }
    }
}

args butlast(::hot::str/split(::hot::env/get("MATCHED_ARGS", ""), "\\n"))
k Int(first(args))
for-each(rest(args), (a) { println(answer(k, a)) })
"""


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        a = "Int(a)" if task in NUMERIC else "a"
        arms.append(f"        {i} => {{ q{i}({a}) }}")
    return DRIVER.replace("ARMS", "\n".join(arms))


def files():
    return {"suite.hot": "\n\n".join(["::suite ns", *kernels().values(), driver()])}


def build(folder, tools):
    """Check the source is already formatted, then run it on the VM and JIT."""
    step([tools / TOOL, "fmt", "--check", ARTIFACT], cwd=folder)
    return [str(tools / TOOL), "run", ARTIFACT]
