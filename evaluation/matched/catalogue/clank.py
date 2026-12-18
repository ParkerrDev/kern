"""Clank: the shared trees as pure Clank functions, run on its bytecode VM.

Clank has no loops and no mutable arrays (refs are in the spec, but the
checker does not know them). Each while loop becomes a tail-recursive helper
`qKlN` whose parameters are the live loop variables (the lowering of
`functional.py`); it returns the variables the rest of the kernel reads, as a
tuple, plus an `Option<Int>` when the loop body can return early. An `if`
without a return yields the variables it changes; an `if` that returns
continues with the rest of the kernel in each branch. An assignment is a new
immutable binding (`vi`, then `vi1`, ...): a `let` that shadows a name inside
an `if` branch leaks into the other branch (probe/Clank/leak.clk), so names
are never shadowed. The scratch table is `col.rep(0, 257)`, read with `get`
and written by the documented list idiom, rebuilt from `col.take` and
`col.drop` in the helper `put` (one copy per write). Byte i of the string is
`str.ord(str.get(vs, i))`; `str.len` counts code points in O(n), so its value
is bound once as `vlength`. `&&` and `||` short-circuit. Int arithmetic is
the VM's: `+ - *` go through float64, exact up to 2^53. The layout is what
`clank fmt` prints (2-space indent, blocks at the column of their branch,
80 columns), and the build checks it. `clank run` is the only execution
route; it compiles to bytecode at launch.
"""

import ast
from copy import deepcopy
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from ..functional import live, writes
from . import step

NAME = "Clank"
KEY = "clank"
NOTE = "Bytecode for a Go VM, compiled at every launch. Loops become tail calls, and each table write copies the 257-entry list."
VERSION = "dev+cb913c1"
SOURCE = "https://github.com/dalurness/clank"
REVISION = "cb913c1f74a4ee695084336e0876def82c8e84c8"
LICENSE = "MIT"
TOOL = "clank"
DIGEST = "aa00a312cf63f4a4a29b224f1f4637f59a3e095172bbb17b1eac46418ba978e3"
ARTIFACT = "suite.clk"
LAUNCH = ["{tools}/clank", "run", "suite.clk", "--"]
RUN_ENV = {}

WIDTH = 80
OPS = {
    ast.Or: ("||", 1),
    ast.And: ("&&", 2),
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


class Text:
    """An expression that `clank fmt` prints on one line."""

    def __init__(self, text):
        self.text = text


class Let:
    def __init__(self, target, value):
        self.target, self.value = target, value


class Block:
    def __init__(self, lets, value):
        self.lets, self.value = lets, value


class Chain(Block):
    """A function body: `let` lines, then the value, without braces."""


class If:
    def __init__(self, test, yes, no):
        self.test, self.yes, self.no = test, yes, no


class Match:
    def __init__(self, subject, arms):
        self.subject, self.arms = subject, arms


def layout(node, indent):
    """The text `clank fmt` gives node at this indent (internal/formatter)."""
    pad = " " * indent
    if isinstance(node, Text):
        return pad + node.text
    if isinstance(node, Let):
        return f"{pad}let {node.target} = {at(node.value, indent + 2)}"
    if isinstance(node, Chain):
        return "\n".join(layout(n, indent) for n in [*node.lets, node.value])
    if isinstance(node, Block):
        inner = [layout(n, indent + 2) for n in [*node.lets, node.value]]
        return "\n".join([pad + "{", *inner, pad + "}"])
    if isinstance(node, If):
        head = f"{pad}if {node.test} then {layout(node.yes, 0)}"
        if isinstance(node.no, If):
            return f"{head}\n{pad}else {layout(node.no, 0)}"
        no = layout(node.no, 0)
        line = f"{head} else {no}"
        if len(line) <= WIDTH and "\n" not in line:
            return line
        return f"{head}\n{pad}else {no}"
    width = max(len(p) for p, _ in node.arms)
    arms = [f"{pad}  {p.ljust(width)} => {layout(b, 0)}" for p, b in node.arms]
    return "\n".join([f"{pad}match {node.subject} {{", *arms, pad + "}"])


def at(node, indent):
    inline = layout(node, 0)
    return inline if "\n" not in inline else layout(node, indent).lstrip(" ")


def braced(lets, value):
    if not lets:
        return value
    if isinstance(value, Text) and value.text.startswith("-"):
        raise ValueError("a block value on its own line cannot start with -")
    return Block(lets, value)


def joined(lets, value):
    """A branch that ends by binding its own value gives that value directly."""
    if lets and isinstance(value, Text) and lets[-1].target == value.text:
        return braced(lets[:-1], lets[-1].value)
    return braced(lets, value)


def tuple_of(names):
    return names[0] if len(names) == 1 else "(" + ", ".join(names) + ")"


def typ(name):
    return {"s": "Str", "table": "[Int]"}.get(name, "Int")


def returns(node):
    return any(isinstance(n, ast.Return) for n in ast.walk(node))


def signature(params, result):
    line = f"({', '.join(params)}) -> <> {result}"
    if len(line) <= WIDTH:
        return line
    return "(\n" + ",\n".join("  " + p for p in params) + f"\n) -> <> {result}"


def definition(name, params, result, node):
    head = f"{name} : {signature(params, result)} ="
    return head + "\n" + layout(node, 2)


def level(node):
    if isinstance(node, ast.BoolOp | ast.BinOp):
        return OPS[type(node.op)][1]
    if isinstance(node, ast.Compare):
        return OPS[type(node.ops[0])][1]
    return 9


def expr(node, env):
    if isinstance(node, ast.Constant):
        return str(node.value)
    if isinstance(node, ast.Name):
        return env[node.id]
    if isinstance(node, ast.Subscript):
        index = expr(node.slice, env)
        if node.value.id == "table":
            return f"get({env['table']}, {index})"
        return f"str.ord(str.get({env['s']}, {index}))"
    if isinstance(node, ast.Call):
        return f"str.len({env['s']})"
    if isinstance(node, ast.UnaryOp):
        if not isinstance(node.operand, ast.Constant | ast.Name):
            raise ValueError("clank fmt drops the parentheses of -(...)")
        return "-" + expr(node.operand, env)
    if isinstance(node, ast.BoolOp):
        op, parts = node.op, node.values
    elif isinstance(node, ast.Compare):
        if len(node.ops) != 1:
            raise ValueError("chained comparison")
        op, parts = node.ops[0], [node.left, *node.comparators]
    else:
        op, parts = node.op, [node.left, node.right]
    text, mine = OPS[type(op)]
    out = []
    for k, part in enumerate(parts):
        own, inner = level(part), expr(part, env)
        out.append(f"({inner})" if own < mine or k and own == mine else inner)
    return f" {text} ".join(out)


class Scope:
    """Clank names of one function: every name is bound once."""

    def __init__(self, params):
        self.used = {"v" + n for n in params}

    def fresh(self, name):
        text, k = "v" + name, 0
        while text in self.used:
            k += 1
            text = f"v{name}{k}"
        self.used.add(text)
        return text


def measured(nodes):
    """Bind the string's O(n) length once, as `vlength`, when the tree reads it."""
    calls = [n for st in nodes for n in ast.walk(st) if isinstance(n, ast.Call)]
    if not calls:
        return nodes

    class Swap(ast.NodeTransformer):
        def visit_Call(self, _):
            return ast.Name("length", ast.Load())

    first = ast.Assign([ast.Name("length", ast.Store())], deepcopy(calls[0]))
    return [first, *(Swap().visit(deepcopy(st)) for st in nodes)]


class Kernel:
    def __init__(self, index, task):
        self.name = f"q{index}"
        self.arg = "n" if task in NUMERIC else "s"
        self.nodes = measured(body(task))
        self.helpers = []

    def assignment(self, st, env):
        target = st.target if isinstance(st, ast.AugAssign) else st.targets[0]
        if isinstance(st.value, ast.BinOp) and isinstance(st.value.left, ast.List):
            return "table", "col.rep(0, 257)"
        value = st.value
        if isinstance(st, ast.AugAssign):
            value = ast.BinOp(target, st.op, st.value)
        if isinstance(target, ast.Subscript):
            index = expr(target.slice, env)
            return "table", f"put({env['table']}, {index}, {expr(value, env)})"
        return target.id, expr(value, env)

    def block(self, scope, nodes, env, end, parent):
        """The lets and final value of statements that continue with `end`."""
        lets, env = [], dict(env)
        for k, st in enumerate(nodes):
            rest = nodes[k + 1 :]
            if isinstance(st, ast.Return):
                return lets, parent(expr(st.value, env))
            if isinstance(st, ast.While):
                outputs, early, call = self.loop(st, rest, env, end)
                if early:
                    return lets, self.early(scope, call, outputs, rest, env, end, parent)
                names = [scope.fresh(n) for n in outputs]
                lets.append(Let(tuple_of(names), Text(call)))
                env.update(zip(outputs, names))
            elif isinstance(st, ast.If) and returns(st):
                test = expr(st.test, env)
                yes = braced(*self.block(scope, st.body + rest, env, end, parent))
                no = braced(*self.block(scope, st.orelse + rest, env, end, parent))
                return lets, If(test, yes, no)
            elif isinstance(st, ast.If):
                outputs = sorted(writes([st]) & live(rest, end.live))

                def done(state, outputs=outputs):
                    return Text(tuple_of([state[n] for n in outputs]))

                done.live = set(outputs)
                yes = joined(*self.block(scope, st.body, env, done, None))
                no = joined(*self.block(scope, st.orelse, env, done, None))
                test = expr(st.test, env)
                names = [scope.fresh(n) for n in outputs]
                lets.append(Let(tuple_of(names), If(test, yes, no)))
                env.update(zip(outputs, names))
            else:
                name, value = self.assignment(st, env)
                env[name] = scope.fresh(name)
                lets.append(Let(env[name], Text(value)))
        return lets, end(env)

    def loop(self, node, rest, env, end):
        key = f"{self.name}l{len(self.helpers) + 1}"
        self.helpers.append(None)
        slot = len(self.helpers) - 1
        outputs = sorted(writes(node.body) & live(rest, end.live))
        args = sorted(env.keys() & live([node], outputs))
        early = returns(node)
        shape = [typ(n) for n in outputs]
        if early:
            shape.insert(0, "Option<Int>")
        scope = Scope(args)
        own = {n: "v" + n for n in args}

        def leave(answer):
            if answer:
                values = ["[]" if n == "table" else "0" for n in outputs]
                values.insert(0, f"Some({answer})")
            else:
                values = [own.get(n, "0") for n in outputs]
                if early:
                    values.insert(0, "None")
            return Text(tuple_of(values))

        def again(state):
            return Text(f"{key}({', '.join(state[n] for n in args)})")

        again.live = set(args)
        step = braced(*self.block(scope, node.body, own, again, leave))
        code = If(expr(node.test, own), step, leave(None))
        params = [f"v{n}: {typ(n)}" for n in args]
        self.helpers[slot] = definition(key, params, tuple_of(shape), code)
        return outputs, early, f"{key}({', '.join(env[n] for n in args)})"

    def early(self, scope, call, outputs, rest, env, end, parent):
        """Continue after a loop that may have returned: `Some` carries the answer."""
        names = [scope.fresh(n) for n in outputs]
        later = braced(*self.block(scope, rest, {**env, **dict(zip(outputs, names))}, end, parent))
        if outputs:
            skip = tuple_of(["Some(answer)", *["_"] * len(outputs)])
            arms = [(skip, parent("answer")), (tuple_of(["None", *names]), later)]
        else:
            arms = [("Some(answer)", parent("answer")), ("None", later)]
        return Match(call, arms)

    def render(self):
        def missing(_):
            raise ValueError(self.name)

        missing.live = set()
        scope = Scope([self.arg])
        env = {self.arg: "v" + self.arg}
        lets, value = self.block(scope, self.nodes, env, missing, Text)
        if lets and isinstance(value, Text) and value.text.startswith("-"):
            raise ValueError("a body value on its own line cannot start with -")
        code = Chain(lets, value) if lets else value
        main = definition(self.name, [f"v{self.arg}: {typ(self.arg)}"], "Int", code)
        return "\n\n".join([*self.helpers, main])


@cache
def kernels():
    return {task: Kernel(i, task).render() for i, task in enumerate(TASKS)}


PRELUDE = """type Option<a> = Some(a) | None

put : (xs: [Int], i: Int, v: Int) -> <> [Int] =
  col.take(xs, i) ++ [v] ++ col.drop(xs, i + 1)

to-int : (a: Str) -> <> Int =
  match str.int(a) {
    Some(n) => n
    None    => 0
  }"""

DRIVER = """run : (k: Int, a: Str) -> <> Int =
  match k {
ARMS
  }

main : () -> <io> () =
  match cli.args() {
    [k, ..xs] => let task = to-int(k) in for a in xs do print(show(run(task, a)))
    _         => ()
  }
"""


def driver():
    width = len(str(len(TASKS)))
    arms = []
    for i, task in enumerate(TASKS):
        arg = "to-int(a)" if task in NUMERIC else "a"
        arms.append(f"    {str(i).ljust(width)} => q{i}({arg})")
    arms.append(f"    {'_'.ljust(width)} => 0")
    return DRIVER.replace("ARMS", "\n".join(arms))


def files():
    return {"suite.clk": "\n\n".join([PRELUDE, *kernels().values(), driver()])}


def build(folder, tools):
    clank = tools / TOOL
    step([clank, "fmt", "--check", "suite.clk"], cwd=folder)
    step([clank, "check", "suite.clk"], cwd=folder)
    return [str(clank), "run", "suite.clk", "--"]
