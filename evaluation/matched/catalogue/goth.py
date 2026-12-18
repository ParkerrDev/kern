"""Goth: the shared trees as tail-recursive Goth functions, run by the `goth` interpreter.

Goth has no loops, no mutation and no parameter names: a function's arguments
are De Bruijn indices (`₀` is the last argument, and every `let` or `λ→` in
between shifts them by one). A `let` does carry a name, which the body may use
instead of its index, so every assignment is a `let` named after the tree
variable (`let vi = ... in`, shadowing the old binding) and is read by that
name, while a function argument is read by its index. A `while` becomes a
function that calls itself in tail position and whose `else` arm runs the rest
of the block; the code after an `if` both of whose branches fall through moves
into a join function unless it is one expression. Every function returns the
kernel's answer, so `return` is the value itself, and the interpreter
trampolines tail calls. A lone guarded assignment is a `let` of an `if`.

`∧` and `∨` short-circuit, as C does. The string arrives as `bytes` of the
input, a tensor of byte values with O(1) indexing and `len`, inlined. The table
is the fill literal `[257; 0]`. Tensors are immutable and Goth has no element
update, so a write is the shared `updateAt` (the name and signature of the one
in stdlib/list.goth, which the interpreter does not ship), built from `take`,
`⊕` and `drop`, the slicing stdlib's `rotateLeft` uses: a new 257-slot tensor
per write. stdlib's own body maps a lambda over `iota` and is about four times
slower, which puts `edit` and `partition` past the 20 second limit. Integers
are Goth's i128-backed `I64`; `/` and `%` truncate, as C does. There is no
formatter, so the layout follows the official examples: `let x = v in` chains,
and `then`/`else` arms under their `if`.

`goth FILE a b` binds each argument to one parameter of `main`, so `main` has a
fixed arity and cannot take k plus N inputs. The arguments therefore arrive on
stdin (INPUT = "stdin"). `readLine` cannot tell an empty line from the end of
input, so the driver reads all of stdin with `readFile "/dev/stdin"` and splits
it with `lines`. The dispatch `match` ends each arm with `;`, since a body
would otherwise apply to the next arm's literal. The documented route is the
interpreter (the LLVM compiler is shelved), launched as `goth suite.goth`.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from ..functional import live, writes
from . import step

NAME = "Goth"
KEY = "goth"
NOTE = "Runs on its tree-walking interpreter and reads its inputs on stdin. Loops become self tail calls, and the table updates through its own take and drop helper."
VERSION = "0.2.0"
SOURCE = "https://github.com/sigilante/goth"
REVISION = "125bae73a504ea18b1ba784aaa05d86debb10c77"
LICENSE = "MIT"
TOOL = "goth"
DIGEST = "0dc77da3d66a0405df51ed488074b7d70a54664edd06534a5787f2e76c31313f"
ARTIFACT = "suite.goth"
LAUNCH = ["{tools}/goth", "suite.goth"]
RUN_ENV = {}
INPUT = "stdin"

INDENT = "     "
# Binding strength from the lexer's operator table (low to high).
OPS = {
    ast.Or: ("∨", 3),
    ast.And: ("∧", 4),
    ast.Eq: ("=", 5),
    ast.NotEq: ("≠", 5),
    ast.Lt: ("<", 5),
    ast.LtE: ("≤", 5),
    ast.Gt: (">", 5),
    ast.GtE: ("≥", 5),
    ast.Add: ("+", 7),
    ast.Sub: ("-", 7),
    ast.Mult: ("×", 8),
    ast.FloorDiv: ("/", 8),
    ast.Mod: ("%", 8),
}
UNARY, APPLY, ATOM = 9, 10, 11
TYPES = {"s": "[n]I64", "table": "[257]I64"}
DIGITS = "₀₁₂₃₄₅₆₇₈₉"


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


def arm(head, lines):
    return [head + lines[0], *(INDENT + line for line in lines[1:])]


def choice(test, yes, no):
    """`if` with `then` on its line when that arm is one line, as the examples do."""
    if len(yes) == 1:
        return [f"if {test} then {yes[0]}", *arm("else ", no)]
    return [f"if {test}", *arm("then ", yes), *arm("else ", no)]


def index(k):
    """A De Bruijn index: a subscript digit, or the ASCII `_k` past nine."""
    return DIGITS[k] if k < len(DIGITS) else f"_{k}"


class Scope:
    """`depth` bindings are in reach; `env` maps a tree name to a parameter's
    position (an int) or to the name of the `let` holding it."""

    def __init__(self, depth, env):
        self.depth, self.env = depth, env

    def ref(self, name):
        slot = self.env[name]
        return slot if isinstance(slot, str) else index(self.depth - 1 - slot)

    def bind(self, name):
        return Scope(self.depth + 1, {**self.env, name: "v" + name})


def params(names):
    return Scope(len(names), {name: i for i, name in enumerate(names)})


class Continuation:
    """Where a block goes when it falls off its end: a call of `name` with `params`."""

    def __init__(self, name, params):
        self.name, self.params, self.live = name, params, set(params)

    def render(self, scope):
        if self.name is None:
            raise ValueError("a tree must end in a return")
        return " ".join([self.name, *(scope.ref(p) for p in self.params)])


class Kernel:
    def __init__(self, task):
        self.name = f"q{list(TASKS).index(task)}"
        self.nodes = body(task)
        self.arg = "n" if task in NUMERIC else "s"
        self.functions = []
        self.serial = 0

    def operand(self, node, scope, parent, tight):
        text, level = self.expr(node, scope)
        return text if level > parent or level == parent and not tight else f"({text})"

    def expr(self, node, scope):
        """Render a value: (text, binding level)."""
        if isinstance(node, ast.Constant):
            return str(node.value), ATOM
        if isinstance(node, ast.Name):
            return scope.ref(node.id), ATOM
        if isinstance(node, ast.Call):
            return f"len {scope.ref('s')}", APPLY
        if isinstance(node, ast.Subscript):
            return f"{scope.ref(node.value.id)}[{self.expr(node.slice, scope)[0]}]", ATOM
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return "-" + self.operand(node.operand, scope, APPLY, True), UNARY
        if isinstance(node, ast.BoolOp):
            sign, level = OPS[type(node.op)]
            parts = [self.operand(v, scope, level, i > 0) for i, v in enumerate(node.values)]
            return f" {sign} ".join(parts), level
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left, op, right = node.left, node.ops[0], node.comparators[0]
        elif isinstance(node, ast.BinOp):
            left, op, right = node.left, node.op, node.right
        else:
            raise ValueError(ast.dump(node))
        sign, level = OPS[type(op)]
        tight = isinstance(node, ast.Compare)
        a = self.operand(left, scope, level, tight)
        return f"{a} {sign} {self.operand(right, scope, level, True)}", level

    def helper(self, tag):
        """A name and a place for a new function, so functions read in order of use."""
        self.serial += 1
        self.functions.append(None)
        return len(self.functions) - 1, f"{self.name}{tag}{self.serial}"

    def function(self, slot, name, params, lines):
        if not params:
            raise ValueError(f"{name} would take no arguments")
        signature = " → ".join([*(TYPES.get(p, "I64") for p in params), "I64"])
        text = "\n".join([f"╰─ {lines[0]}", *("   " + line for line in lines[1:])])
        self.functions[slot] = f"╭─ {name} : {signature}\n{text}"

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
        names = sorted(scope.env.keys() & live([node], after))
        slot, name = self.helper("l")
        again = Continuation(name, names)
        inner = params(names)
        test = self.expr(node.test, inner)[0]
        step = self.block(node.body, inner, again)
        done = self.block(rest, inner, k)
        self.function(slot, name, names, choice(test, step, done))
        return [again.render(scope)]

    def branch(self, node, rest, scope, k):
        test = self.expr(node.test, scope)[0]
        if rest and falls(node.body) and falls(node.orelse) and self.trial(rest, scope, k) is None:
            names = sorted(live(rest, k.live) & (scope.env.keys() | writes([node])))
            slot, name = self.helper("j")
            self.function(slot, name, names, self.block(rest, params(names), k))
            k, rest = Continuation(name, names), []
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
        """The Goth text of the value an assignment stores, and its binding level."""
        place = target(st)
        if ast.unparse(st) == "table = [0] * 257":
            return "[257; 0]", ATOM
        node = ast.BinOp(place, st.op, st.value) if isinstance(st, ast.AugAssign) else st.value
        if not isinstance(place, ast.Subscript):
            return self.expr(node, scope)
        args = [self.operand(n, scope, APPLY, True) for n in (place.slice, node)]
        return f"updateAt {' '.join(args)} {scope.ref('table')}", APPLY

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
                value = f"if {test} then {self.value(found, scope)[0]} else {scope.ref(key)}"
            else:
                key = owner(target(st))
                value = self.value(st, scope)[0]
            lines.append(f"let v{key} = {value} in")
            scope = scope.bind(key)
        return [*lines, k.render(scope)]

    def render(self):
        self.functions.append(None)
        lines = self.block(self.nodes, params([self.arg]), Continuation(None, ()))
        self.function(0, self.name, [self.arg], lines)
        return "\n\n".join(self.functions)


@cache
def kernels():
    return {task: Kernel(task).render() for task in TASKS}


UPDATE = """╭─ updateAt : ℤ → α → [n]α → [n]α
╰─ take ₂ ₀ ⊕ [₁] ⊕ drop (₂ + 1) ₀"""

DRIVER = """╭─ answer : I64 → String → I64
╰─ match ₁ {
ARMS
     _ → 0
   }

╭─ emit : I64 → [n]String → I64 → ()
╰─ if ₀ < len ₁
   then let _ = print (answer ₂ ₁[₀]) in
        emit ₃ ₂ (₁ + 1)
   else ⟨⟩

╭─ main : () → ()
╰─ let args = lines (readFile "/dev/stdin") in
   emit (parseInt args[0]) args 1
"""


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        a = "parseInt ₀" if task in NUMERIC else "bytes ₀"
        arms.append(f"     {i} → q{i} ({a});")
    return DRIVER.replace("ARMS", "\n".join(arms))


def files():
    return {ARTIFACT: "\n\n".join([UPDATE, *kernels().values(), driver()])}


def build(folder, tools):
    """Parse the program once; the interpreter runs the source on each launch."""
    goth = tools / TOOL
    out = step([goth, "--parse-only", ARTIFACT], cwd=folder)
    if "Parsed:" not in out:
        raise RuntimeError(out)
    return [str(goth), ARTIFACT]
