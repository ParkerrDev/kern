"""Aver: the shared trees as tail-recursive Aver functions, compiled through Aver's Rust backend.

Aver has no loops, no `if` and no mutation, and a match arm is one line. Each
tree is lowered in continuation-passing style: a `while` becomes a
tail-recursive function whose `false` arm runs the rest of the block, an `if`
becomes `match test` with `true`/`false` arms, an arm or a loop body that needs
bindings moves into a helper function, and the code after an `if` both of whose
branches fall through moves into a join function. Every function returns the
kernel's answer, so `return` is the value itself; mutual tail calls are
trampolined by the compiler. An assignment is a new immutable binding (`vi`,
then `vi1`, ...), a lone guarded assignment is a binding to a `match`.

The table is a `Vector<Int>` read with `Vector.get` and written with
`Vector.set` (both return an `Option`, opened with `Option.withDefault`). A
string that is indexed is turned into `Bytes` once (`String.toUtf8`) and read
with `Bytes.get`; its length is `Bytes.len`, otherwise `String.byteLength`,
both O(1) and inlined. `//` and `%` are `Int.div` and `Int.mod` (Euclidean),
which return `Result` unless the divisor is a nonzero literal, opened with
`Result.withDefault`. `Bool.and` and `Bool.or` evaluate both operands, so an
operand that indexes, divides or calls is written as a `match` instead. Int is
Aver's arbitrary-precision integer.

The docs name the bytecode VM for development and Rust code generation for
deployment, so the suite is compiled with `aver compile` and built with
`cargo build --release` as docs/rust.md prescribes. The runtime crate the
generated project needs (aver-rt 0.4.24-dev, from the same commit) is not
published, so it is kept beside the compiler and named with AVER_RUNTIME_PATH,
the documented switch for that.
"""

import ast
from functools import cache
import shutil

from ..cases import NUMERIC, TASKS
from ..emit import body
from ..functional import live, writes
from . import step

NAME = "Aver"
KEY = "aver"
NOTE = "Native build through its Rust backend. Loops, branches and returns are lowered to 447 functions, since Aver has none of them."
VERSION = "0.40.0-dev"
SOURCE = "https://github.com/jasisz/aver"
REVISION = "3f4a835ab015b93a7d9b7c7612ab9dffc003c473"
LICENSE = "MIT"
TOOL = "aver"
DIGEST = "445d9bc220fc8fc4becd80ec33e8b732158464b42e1069d1c2dad4e8de0757f1"
ARTIFACT = "suite"
LAUNCH = ["./suite"]
RUN_ENV = {}

INDENT = "    "
OPS = {
    ast.Add: ("+", 2),
    ast.Sub: ("-", 2),
    ast.Mult: ("*", 3),
    ast.Eq: ("==", 1),
    ast.NotEq: ("!=", 1),
    ast.Lt: ("<", 1),
    ast.LtE: ("<=", 1),
    ast.Gt: (">", 1),
    ast.GtE: (">=", 1),
}
ATOM = 5


def risky(node):
    """Can evaluating this operand fault in C (indexing, division, remainder or a call)?"""
    return any(
        isinstance(n, ast.Subscript | ast.Call)
        or isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod | ast.FloorDiv)
        for n in ast.walk(node)
    )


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


def literal(node):
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return literal(node.operand)
    return isinstance(node, ast.Constant) and node.value != 0


def arm(head, lines):
    return [head + lines[0], *(INDENT + line for line in lines[1:])]


def choice(test, yes, no):
    return [f"match {test}", *arm(INDENT + "true -> ", yes), *arm(INDENT + "false -> ", no)]


class Continuation:
    """Where a block goes when it falls off its end: a call of `name` with `params`."""

    def __init__(self, name, params):
        self.name, self.params, self.live = name, params, set(params)

    def render(self, env):
        if self.name is None:
            raise ValueError("a tree must end in a return")
        return f"{self.name}({', '.join(env[p] for p in self.params)})"


class Scope:
    def __init__(self, params=()):
        self.used = {"v" + p for p in params}
        self.lines = []

    def fresh(self, base):
        name, k = base, 0
        while name in self.used:
            k += 1
            name = f"{base}{k}"
        self.used.add(name)
        return name

    def bind(self, base, value):
        name = self.fresh(base)
        self.lines.extend([f"{name} = {value[0]}", *value[1:]])
        return name


class Kernel:
    def __init__(self, task):
        self.name = f"q{list(TASKS).index(task)}"
        self.nodes = body(task)
        self.arg = "n" if task in NUMERIC else "s"
        tree = ast.Module(self.nodes, [])
        if any(any(c.isdigit() for c in n.id) for n in ast.walk(tree) if isinstance(n, ast.Name)):
            raise ValueError("versioned names need tree names without digits")
        self.bytes = any(
            isinstance(n, ast.Subscript) and n.value.id == "s" for n in ast.walk(tree)
        )
        self.functions = []
        self.serial = 0

    def typ(self, name):
        if name == "s":
            return "Bytes" if self.bytes else "String"
        return "Vector<Int>" if name == "table" else "Int"

    def operand(self, node, env, parent, tight):
        text, level = self.expr(node, env)
        return text if level > parent or level == parent and not tight else f"({text})"

    def expr(self, node, env):
        """Render a value: (text, binding level)."""
        if isinstance(node, ast.Constant):
            return str(node.value), ATOM
        if isinstance(node, ast.Name):
            return env[node.id], ATOM
        if isinstance(node, ast.Call):
            s = env["s"]
            return (f"Bytes.len({s})" if self.bytes else f"String.byteLength({s})"), ATOM
        if isinstance(node, ast.Subscript):
            index = self.expr(node.slice, env)[0]
            if node.value.id == "s":
                return f"Option.withDefault(Bytes.get({env['s']}, {index}), 0)", ATOM
            return f"Option.withDefault(Vector.get({env['table']}, {index}), 0)", ATOM
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return "-" + self.operand(node.operand, env, 4, True), 4
        if isinstance(node, ast.BoolOp):
            return self.boolean(node, env)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod | ast.FloorDiv):
            name = "Int.mod" if isinstance(node.op, ast.Mod) else "Int.div"
            a, b = self.expr(node.left, env)[0], self.expr(node.right, env)[0]
            call = f"{name}({a}, {b})"
            return (call if literal(node.right) else f"Result.withDefault({call}, 0)"), ATOM
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left, op, right = node.left, node.ops[0], node.comparators[0]
        elif isinstance(node, ast.BinOp):
            left, op, right = node.left, node.op, node.right
        else:
            raise ValueError(ast.dump(node))
        sign, level = OPS[type(op)]
        a = self.operand(left, env, level, isinstance(node, ast.Compare))
        return f"{a} {sign} {self.operand(right, env, level, True)}", level

    def boolean(self, node, env):
        """`Bool.and`/`Bool.or` over operands that cannot fault, folded to the left."""
        text = self.expr(node.values[0], env)[0]
        for value in node.values[1:]:
            text = self.both(node.op, text, value, env)
        return text, ATOM

    def both(self, op, text, value, env):
        if risky(value):
            raise ValueError("an operand that can fault needs the conditional form")
        name = "Bool.and" if isinstance(op, ast.And) else "Bool.or"
        return f"{name}({text}, {self.expr(value, env)[0]})"

    def condition(self, node, env):
        """A test as lines: one expression, or a `match` where an operand must not run."""
        if not isinstance(node, ast.BoolOp) or not any(map(risky, node.values[1:])):
            return [self.expr(node, env)[0]]
        lines = self.condition(node.values[0], env)
        for value in node.values[1:]:
            if len(lines) > 1:
                raise ValueError("only the last operand may need the conditional form")
            if not risky(value):
                lines = [self.both(node.op, lines[0], value, env)]
            elif isinstance(node.op, ast.And):
                lines = choice(lines[0], self.condition(value, env), ["false"])
            else:
                lines = choice(lines[0], ["true"], self.condition(value, env))
        return lines

    def test(self, node, env, scope):
        lines = self.condition(node, env)
        return lines[0] if len(lines) == 1 else scope.bind("c", lines)

    def helper(self, tag, statements, env, k):
        """Move a block into a function of the names it reads; return the call."""
        params = sorted(env.keys() & live(statements, k.live))
        slot, name = self.reserve(tag)
        scope = Scope(params)
        lines = self.block(statements, {p: "v" + p for p in params}, scope, k)
        self.function(slot, name, params, scope.lines + lines)
        return f"{name}({', '.join(env[p] for p in params)})"

    def function(self, slot, name, params, lines):
        signature = ", ".join(f"v{p}: {self.typ(p)}" for p in params)
        text = "\n".join(INDENT + line for line in lines)
        self.functions[slot] = f"fn {name}({signature}) -> Int\n{text}"

    def reserve(self, tag):
        """A name and a place for a new function, so functions read in order of use."""
        self.serial += 1
        self.functions.append(None)
        return len(self.functions) - 1, f"{self.name}{tag}{self.serial}"

    def trial(self, statements, env, k, alone=False):
        """Render a block as one expression, or None when it needs bindings (or, if
        alone, functions of its own); a failed trial leaves no trace."""
        mark = len(self.functions), self.serial
        scope = Scope()
        lines = self.block(statements, env, scope, k)
        if scope.lines or alone and len(self.functions) > mark[0]:
            del self.functions[mark[0] :]
            self.serial = mark[1]
            return None
        return lines

    def inline(self, tag, statements, env, k):
        """An arm: the block itself when it is one expression, else a helper call."""
        return self.trial(statements, env, k) or [self.helper(tag, statements, env, k)]

    def loop(self, node, rest, env, k):
        after = live(rest, k.live)
        params = sorted(env.keys() & live([node], after))
        slot, name = self.reserve("l")
        inner = {p: "v" + p for p in params}
        again = Continuation(name, params)
        loop_scope = Scope(params)
        test = self.test(node.test, inner, loop_scope)
        step = self.inline("b", node.body, inner, again)
        done = self.inline("e", rest, inner, k)
        self.function(slot, name, params, loop_scope.lines + choice(test, step, done))
        return [again.render(env)]

    def branch(self, node, rest, env, scope, k):
        test = self.test(node.test, env, scope)
        if rest and falls(node.body) and falls(node.orelse):
            shared = self.trial(rest, env, k, alone=True)
            if shared is None or len(shared) > 1:
                params = sorted(live(rest, k.live) & (env.keys() | writes([node])))
                slot, name = self.reserve("j")
                join_scope = Scope(params)
                lines = self.block(rest, {p: "v" + p for p in params}, join_scope, k)
                self.function(slot, name, params, join_scope.lines + lines)
                k = Continuation(name, params)
                rest = []
        yes = self.inline("b", node.body + rest, env, k)
        no = self.inline("b", node.orelse + rest, env, k)
        return choice(test, yes, no)

    def guarded(self, node, env):
        """`if test: x = value` with no else: the target and its new value, or None."""
        if node.orelse or len(node.body) != 1:
            return None
        st = node.body[0]
        if not isinstance(st, ast.Assign | ast.AugAssign) or ast.unparse(target(st)) == "table":
            return None
        key = owner(target(st))
        return (key, self.value(st, env)) if key in env else None

    def value(self, st, env):
        """The Aver text of the value an assignment stores."""
        place = target(st)
        if ast.unparse(st) == "table = [0] * 257":
            return "Vector.new(257, 0)"
        node = ast.BinOp(place, st.op, st.value) if isinstance(st, ast.AugAssign) else st.value
        text = self.expr(node, env)[0]
        if isinstance(place, ast.Subscript):
            t = env["table"]
            index = self.expr(place.slice, env)[0]
            return f"Option.withDefault(Vector.set({t}, {index}, {text}), {t})"
        return text

    def block(self, statements, env, scope, k):
        """Bind the block's assignments into scope; return its tail as lines."""
        for i, st in enumerate(statements):
            rest = statements[i + 1 :]
            if isinstance(st, ast.Return):
                return [self.expr(st.value, env)[0]]
            if isinstance(st, ast.While):
                return self.loop(st, rest, env, k)
            if isinstance(st, ast.If):
                found = self.guarded(st, env)
                if found is None:
                    return self.branch(st, rest, env, scope, k)
                key, value = found
                test = self.test(st.test, env, scope)
                env = {**env, key: scope.bind("v" + key, choice(test, [value], [env[key]]))}
                continue
            key = owner(target(st))
            env = {**env, key: scope.bind("v" + key, [self.value(st, env)])}
        return [k.render(env)]

    def render(self):
        scope = Scope([self.arg])
        env = {self.arg: "v" + self.arg}
        if self.bytes:
            env["s"] = scope.bind("bytes", ["String.toUtf8(vs)"])
        lines = self.block(self.nodes, env, scope, Continuation(None, ()))
        signature = "vn: Int" if self.arg == "n" else "vs: String"
        text = "\n".join(INDENT + line for line in scope.lines + lines)
        return "\n\n".join([*self.functions, f"fn {self.name}({signature}) -> Int\n{text}"])


@cache
def kernels():
    return {task: Kernel(task).render() for task in TASKS}


HEADER = """module Suite
    intent = "The matched CLI study: kernel k over every later argument."
    exposes [main]
    depends [Bytes]
    effects [Args.get, Console.print]"""

DRIVER = """fn answer(k: Int, a: String) -> Int
    match k
ARMS
        _ -> 0

fn run(k: Int, xs: List<String>) -> Unit
    ! [Console.print]
    match xs
        [] -> Unit
        [a, ..rest] -> emit(k, a, rest)

fn emit(k: Int, a: String, rest: List<String>) -> Unit
    ! [Console.print]
    Console.print("{answer(k, a)}")
    run(k, rest)

fn main() -> Unit
    ! [Args.get, Console.print]
    match Args.get()
        [] -> Unit
        [k, ..xs] -> run(Result.withDefault(Int.fromString(k), 0), xs)
"""


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        a = "Result.withDefault(Int.fromString(a), 0)" if task in NUMERIC else "a"
        arms.append(f"        {i} -> q{i}({a})")
    return DRIVER.replace("ARMS", "\n".join(arms))


def files():
    return {"suite.av": "\n\n".join([HEADER, *kernels().values(), driver()])}


def build(folder, tools):
    env = {"AVER_RUNTIME_PATH": str(tools / "aver-rt")}
    step([tools / TOOL, "compile", "suite.av", "-o", "rust"], cwd=folder, env=env)
    step(["cargo", "build", "--release", "--offline"], cwd=folder / "rust")
    shutil.copy2(folder / "rust/target/release/suite", folder / "suite")
    shutil.rmtree(folder / "rust/target")
    return ["suite"]
