"""Vera: the shared trees as tail-recursive Vera functions, compiled once to a WASI 0.2 component.

Vera has no loops, no mutation and no variable names: every binding is a typed
De Bruijn slot (`@Int.0` is the most recent `Int`), so the emitter keeps a stack
of the live `Int` bindings and writes each read as its distance from the top.
A `while` becomes a function that calls itself in tail position and whose
`else` arm runs the rest of the block, an `if` is Vera's `if ... then { } else
{ }` expression, and the code after an `if` both of whose branches fall through
moves into a join function unless it is one expression. Every function returns
the kernel's answer, so `return` is the value itself; Vera compiles tail calls
to WASM `return_call`. A loop function declares `Diverge`, the documented
marker for recursion with no `decreases` measure (a `while` has none the
emitter could state), and the effect reaches every caller up to `main`. An
assignment is a new `let`, a lone guarded assignment a `let` of an `if`.

`&&` and `||` short-circuit. `s[i]` is `string_char_code`, an O(1) byte read,
and `len(s)` is `string_length`, inlined. Both are `Nat`, and so is every `%`:
a subtraction of two `Nat` operands is a `Nat` subtraction that traps when
negative, so its left operand is widened with `nat_to_int` there and nowhere
else. The table is an immutable `Array<Int>`: Vera has no element update, so a
write is the shared `put`, an `array_mapi` that rebuilds the 257 slots, with
the index bounds as its precondition (checked at run time, as reads are).
`/` and `%` are Euclidean. The layout is `vera fmt` output.

Arguments reach a program only on the WASI 0.2 target (`IO.args`). `vera run`
compiles the source on every launch; the documented deployment route compiles
once with `vera compile --target wasi-p2` and runs the component with stock
`wasmtime run file.wasm` (TOOLCHAIN.md, spec chapter 13), so that is the build
and the launch. wasmtime 51.0.0 is the release matching the wasmtime-py 51.0.0
that `vera run` embeds; its default compilation cache is left as it ships.
"""

import ast
from functools import cache
import re

from ..cases import NUMERIC, TASKS
from ..emit import body
from ..functional import live, writes
from . import step

NAME = "Vera"
KEY = "vera"
NOTE = "Compiled once to a WASI component and run by wasmtime 51. Bindings are typed slots, so the shared variable names cannot appear."
VERSION = "0.2.11"
SOURCE = "https://github.com/aallan/vera"
REVISION = "0d6437536cfcb8d99fc30410eb52a9a669a01c66"
LICENSE = "MIT"
TOOL = "wasmtime/wasmtime"
DIGEST = "64dae1cf5080f3435ed4a06af7a371f9501f4bb459c6af081b28f3a627bf0bf7"
COMPILER = "venv/bin/vera"
ARTIFACT = "suite.wasm"
LAUNCH = ["{tools}/wasmtime/wasmtime", "run", "suite.wasm"]
RUN_ENV = {}

INDENT = "  "
# Binding strength from SKILL.md's operator table (low to high).
OPS = {
    ast.Or: ("||", 3),
    ast.And: ("&&", 4),
    ast.Eq: ("==", 5),
    ast.NotEq: ("!=", 5),
    ast.Lt: ("<", 6),
    ast.LtE: ("<=", 6),
    ast.Gt: (">", 6),
    ast.GtE: (">=", 6),
    ast.Add: ("+", 7),
    ast.Sub: ("-", 7),
    ast.Mult: ("*", 8),
    ast.FloorDiv: ("/", 8),
    ast.Mod: ("%", 8),
}
UNARY, ATOM = 9, 10
TYPES = {"s": "String", "table": "Array<Int>"}


def falls(statements):
    """Can control reach the end of this block?"""
    for st in statements:
        if isinstance(st, ast.Return):
            return False
        if isinstance(st, ast.If) and not falls(st.body) and not falls(st.orelse):
            return False
    return True


def target(st):
    return st.target if isinstance(st, ast.AugAssign) else st.targets[0]


def owner(node):
    """The tree name an assignment target writes (`table` for `table[i]`)."""
    return node.id if isinstance(node, ast.Name) else node.value.id


def indent(lines):
    return [INDENT + line for line in lines]


def choice(test, yes, no):
    return [f"if {test} then {{", *indent(yes), "} else {", *indent(no), "}"]


class Scope:
    """The slots in reach: `ints` lists the live Int bindings, oldest first."""

    def __init__(self, ints, env):
        self.ints, self.env = ints, env

    def ref(self, name):
        if name in TYPES:
            return f"@{TYPES[name]}.0"
        return f"@Int.{len(self.ints) - 1 - self.ints.index(self.env[name])}"

    def bind(self, name, slot):
        if name in TYPES:
            return Scope(self.ints, {**self.env, name: name})
        return Scope([*self.ints, slot], {**self.env, name: slot})


class Continuation:
    """Where a block goes when it falls off its end: a call of `name` with `params`."""

    def __init__(self, name, params):
        self.name, self.params, self.live = name, params, set(params)

    def render(self, scope):
        if self.name is None:
            raise ValueError("a tree must end in a return")
        return f"{self.name}({', '.join(scope.ref(p) for p in self.params)})"


class Kernel:
    def __init__(self, task):
        self.name = f"q{list(TASKS).index(task)}"
        self.nodes = body(task)
        self.arg = "n" if task in NUMERIC else "s"
        self.functions = []
        self.serial = 0
        self.slots = 0

    def fresh(self, names):
        """A scope binding `names` as parameters, in order."""
        scope = Scope([], {})
        for name in names:
            self.slots += 1
            scope = scope.bind(name, self.slots)
        return scope

    def operand(self, node, scope, parent, tight):
        text, level, nat = self.expr(node, scope)
        return (text if level > parent or level == parent and not tight else f"({text})"), nat

    def expr(self, node, scope):
        """Render a value: (text, binding level, whether Vera types it `Nat`)."""
        if isinstance(node, ast.Constant):
            return str(node.value), ATOM, False
        if isinstance(node, ast.Name):
            return scope.ref(node.id), ATOM, False
        if isinstance(node, ast.Call):
            return f"string_length({scope.ref('s')})", ATOM, True
        if isinstance(node, ast.Subscript):
            index = self.expr(node.slice, scope)[0]
            if node.value.id == "s":
                return f"string_char_code({scope.ref('s')}, {index})", ATOM, True
            return f"{scope.ref('table')}[{index}]", ATOM, False
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return "-" + self.operand(node.operand, scope, UNARY, True)[0], UNARY, False
        if isinstance(node, ast.BoolOp):
            sign, level = OPS[type(node.op)]
            parts = [self.operand(v, scope, level, i > 0)[0] for i, v in enumerate(node.values)]
            return f" {sign} ".join(parts), level, False
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left, op, right = node.left, node.ops[0], node.comparators[0]
        elif isinstance(node, ast.BinOp):
            left, op, right = node.left, node.op, node.right
        else:
            raise ValueError(ast.dump(node))
        sign, level = OPS[type(op)]
        tight = isinstance(node, ast.Compare)
        a, an = self.operand(left, scope, level, tight)
        b, bn = self.operand(right, scope, level, True)
        if isinstance(node, ast.Compare):
            return f"{a} {sign} {b}", level, False
        if isinstance(op, ast.Mod):
            return f"{a} {sign} {b}", level, True
        if isinstance(op, ast.Sub):
            if an and bn:
                a = f"nat_to_int({self.expr(left, scope)[0]})"
            return f"{a} {sign} {b}", level, False
        return f"{a} {sign} {b}", level, an and bn

    def helper(self, tag):
        """A name and a place for a new function, so functions read in order of use."""
        self.serial += 1
        self.functions.append(None)
        return len(self.functions) - 1, f"{self.name}{tag}{self.serial}"

    def function(self, slot, name, params, lines, loop):
        signature = ", ".join(f"@{TYPES.get(p, 'Int')}" for p in params)
        self.functions[slot] = (name, f"private fn {name}({signature} -> @Int)", lines, loop)

    def trial(self, statements, scope, k):
        """The block as one expression with no bindings or functions of its own, or None."""
        mark = len(self.functions), self.serial
        lines = self.block(statements, scope, k)
        if len(lines) == 1 and not lines[0].startswith("let ") and len(self.functions) == mark[0]:
            return lines
        del self.functions[mark[0] :]
        self.serial = mark[1]
        return None

    def loop(self, node, rest, scope, k):
        after = live(rest, k.live)
        params = sorted(scope.env.keys() & live([node], after))
        slot, name = self.helper("l")
        again = Continuation(name, params)
        inner = self.fresh(params)
        test = self.expr(node.test, inner)[0]
        step = self.block(node.body, inner, again)
        done = self.block(rest, inner, k)
        self.function(slot, name, params, choice(test, step, done), True)
        return [again.render(scope)]

    def branch(self, node, rest, scope, k):
        test = self.expr(node.test, scope)[0]
        if rest and falls(node.body) and falls(node.orelse) and self.trial(rest, scope, k) is None:
            params = sorted(live(rest, k.live) & (scope.env.keys() | writes([node])))
            slot, name = self.helper("j")
            lines = self.block(rest, self.fresh(params), k)
            self.function(slot, name, params, lines, False)
            k, rest = Continuation(name, params), []
        yes = self.block(node.body + rest, scope, k)
        no = self.block(node.orelse + rest, scope, k)
        return choice(test, yes, no)

    def guarded(self, node):
        """`if test: x = value` with no else: the assignment, or None."""
        if node.orelse or len(node.body) != 1:
            return None
        st = node.body[0]
        if not isinstance(st, ast.Assign | ast.AugAssign):
            return None
        return st if ast.unparse(st) != "table = [0] * 257" else None

    def value(self, st, scope):
        """The Vera text of the value an assignment stores."""
        place = target(st)
        if ast.unparse(st) == "table = [0] * 257":
            return "array_map(array_range(0, 257), fn(@Int -> @Int) effects(pure) { 0 })"
        node = ast.BinOp(place, st.op, st.value) if isinstance(st, ast.AugAssign) else st.value
        text = self.expr(node, scope)[0]
        if isinstance(place, ast.Subscript):
            index = self.expr(place.slice, scope)[0]
            return f"put({scope.ref('table')}, {index}, {text})"
        return text

    def bind(self, name, value, scope, lines):
        kind = TYPES.get(name, "Int")
        text = [f"let @{kind} = {value[0]}", *value[1:]]
        lines.extend([*text[:-1], text[-1] + ";"])
        self.slots += 1
        return scope.bind(name, self.slots)

    def block(self, statements, scope, k):
        """The block's bindings and its value, as lines."""
        lines = []
        for i, st in enumerate(statements):
            rest = statements[i + 1 :]
            if isinstance(st, ast.Return):
                return [*lines, self.expr(st.value, scope)[0]]
            if isinstance(st, ast.While):
                return [*lines, *self.loop(st, rest, scope, k)]
            if isinstance(st, ast.If):
                found = self.guarded(st)
                if found is None:
                    return [*lines, *self.branch(st, rest, scope, k)]
                key = owner(target(found))
                test = self.expr(st.test, scope)[0]
                value = choice(test, [self.value(found, scope)], [scope.ref(key)])
                scope = self.bind(key, value, scope, lines)
                continue
            scope = self.bind(owner(target(st)), [self.value(st, scope)], scope, lines)
        return [*lines, k.render(scope)]

    def render(self):
        self.functions.append(None)
        lines = self.block(self.nodes, self.fresh([self.arg]), Continuation(None, ()))
        self.function(0, self.name, [self.arg], lines, False)
        return self.functions


def diverging(functions):
    """Names of the functions that loop or call one that does."""
    found = {name for name, _, _, loop in functions if loop}
    while True:
        more = {
            name
            for name, _, lines, _ in functions
            if any(re.search(rf"\b{other}\(", line) for line in lines for other in found)
        }
        if more <= found:
            return found
        found |= more


def text(name, signature, lines, effects):
    return "\n".join(
        [
            signature,
            "  requires(true)",
            "  ensures(true)",
            f"  effects({effects})",
            "{",
            *indent(lines),
            "}",
        ]
    )


@cache
def kernels():
    out = {}
    for task in TASKS:
        functions = Kernel(task).render()
        loops = diverging(functions)
        out[task] = "\n\n".join(
            text(name, signature, lines, "<Diverge>" if name in loops else "pure")
            for name, signature, lines, _ in functions
        )
    return out


PUT = """private fn put(@Array<Int>, @Int, @Int -> @Array<Int>)
  requires(@Int.1 >= 0 && @Int.1 < array_length(@Array<Int>.0))
  ensures(true)
  effects(pure)
{
  array_mapi(@Array<Int>.0, fn(@Int, @Nat -> @Int) effects(pure) { if @Nat.0 == @Int.2 then { @Int.1 } else { @Int.0 } })
}"""

DRIVER = """private fn answer(@Int, @String -> @Int)
  requires(true)
  ensures(true)
  effects(<Diverge>)
{
  match @Int.0 {
ARMS
    _ -> 0
  }
}

private fn run(@Array<String>, @Int, @Nat -> @Unit)
  requires(true)
  ensures(true)
  effects(<Diverge, IO>)
{
  if @Nat.0 < array_length(@Array<String>.0) then {
    IO.print(string_concat(int_to_string(answer(@Int.0, @Array<String>.0[@Nat.0])), "\\n"));
    run(@Array<String>.0, @Int.0, @Nat.0 + 1)
  } else {
    ()
  }
}

public fn main(@Unit -> @Unit)
  requires(true)
  ensures(true)
  effects(<Diverge, IO>)
{
  let @Array<String> = IO.args(());
  run(@Array<String>.0, result_unwrap_or(parse_int(@Array<String>.0[0]), 0), 1)
}
"""


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        a = "result_unwrap_or(parse_int(@String.0), 0)" if task in NUMERIC else "@String.0"
        arms.append(f"    {i} -> q{i}({a}),")
    return DRIVER.replace("ARMS", "\n".join(arms))


def files():
    return {"suite.vera": "\n\n".join([PUT, *kernels().values(), driver()])}


def build(folder, tools):
    vera = tools / COMPILER
    if step([vera, "--version"], cwd=folder).split() != ["vera", VERSION]:
        raise ValueError(f"expected vera {VERSION} at {vera}")
    step([vera, "fmt", "--check", "suite.vera"], cwd=folder)
    step([vera, "compile", "--target", "wasi-p2", "-o", ARTIFACT, "suite.vera"], cwd=folder)
    return [str(tools / TOOL), "run", ARTIFACT]
