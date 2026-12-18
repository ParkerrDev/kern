"""ll-lang: the shared trees as ll-lang functions, transpiled to F# by lllc and built like the F# entry.

ll-lang has no loops, no mutation, no `and`/`or` and no remainder operator,
so the emitter lowers each tree the way the stdlib itself is written. A
`while` becomes a self tail-recursive function over the variables it needs
(`qNwK`) that returns the variables live after it: one Int alone, several as
a tuple bound with `let (..) =`, and with an early `return` inside, a leading
`Maybe` that the caller matches (`Some` is the returned answer). Reassignment
is a new layout binding of the same `v` name. An `if` without a `return`
becomes an if-expression bound to the variables it changes; an `if` with one
carries the rest of the block into its branches. `a and b` is
`if a / b / else false` and `a or b` is `if a / true / else b` (the stdlib's
own idiom), bound to a temporary before the test that uses it, so the right
side runs only when C would run it. `a % b` is `rem a b`, defined as
`a - a / b * b`, the idiom the stdlib docs use; Int is int64 and `/`
truncates, so both match C. The scratch table is an immutable List[Int]
(`zeros 257`) read by `getAt` and replaced by `setAt`, since ll-lang has no
array and the F# prelude has no list update. `s[i]` is `byteAt`, the one
character of `strSlice s i 1` (O(1)); `strLen` is O(1) and inlined.

`import Std.Maybe` puts lllc in import mode, whose F# prelude carries the
documented `strToInt` and `maybeWithDefault` the single-file prelude lacks; the
driver parses with them. lllc needs the stdlib source for that import: its
v1.2.2 `stdlib/src/Maybe.lll` sits in the tools folder and is passed through
LL_STDLIB_PATH. There is no formatter; the layout follows the user guide's
examples (two-space indent, `else x` on one line, `else if` chains). lllc
writes Prelude.fs, Maybe.fs and Suite.fs, which build with the F# entry's
net10.0 project and `dotnet build` flags on the system SDK and launch on the
same private .NET 10 runtime as that entry.
"""

import ast
import os
import shutil
from functools import cache
from hashlib import sha256
from pathlib import Path
import shlex

from ..build import PROJECT
from ..cases import NUMERIC, TASKS
from ..emit import body
from ..functional import live, writes
from . import step

NAME = "ll-lang"
KEY = "lllang"
NOTE = "Transpiled to F# and built like the F# entry. Loops become tail calls that F# turns into loops."
VERSION = "1.2.2"
SOURCE = "https://github.com/Neftedollar/ll-lang"
REVISION = "a174718d341a9b2d668d762f1be664a95503c84a"
LICENSE = "Apache-2.0"
TOOL = "lllc"
DIGEST = "aad026b020c48f3e1db1237ceb896b297ed659f3b7890435320dfffeb40d0fc6"
ARTIFACT = "out/Suite.dll"
LAUNCH = ["dotnet", "out/Suite.dll"]
RUN_ENV = {}
# Std.Maybe from the v1.2.2 tag, the one stdlib module the suite imports.
STDLIB = "stdlib/src/Maybe.lll"
STDLIB_DIGEST = "34a1699e1d858f47a3adddb610025041f4f3c3967f83945567d04fb7f5353f59"
# The study's .NET entries launch on the `dotnet` first on PATH, a .NET 10
# runtime. MATCHED_DOTNET_SDK may name another `dotnet` with an SDK that
# builds the net10.0 project when that runtime ships none.
SDK = os.environ.get("MATCHED_DOTNET_SDK", "dotnet")

INDENT = "  "
# Binding strength from the language spec's operator table (low to high).
OPS = {
    ast.Eq: ("==", 4),
    ast.NotEq: ("!=", 4),
    ast.Lt: ("<", 4),
    ast.LtE: ("<=", 4),
    ast.Gt: (">", 4),
    ast.GtE: (">=", 4),
    ast.Add: ("+", 6),
    ast.Sub: ("-", 6),
    ast.Mult: ("*", 7),
    ast.FloorDiv: ("/", 7),
}
APPLY, ATOM = 8, 9

PRELUDE = """module Suite

import Std.Maybe

rem(a Int)(b Int) = a - a / b * b

byteAt(s Str)(i Int) =
  match strChars (strSlice s i 1)
    | c :: _ -> charToInt c
    | [] -> 0

zeros(n Int) =
  if n > 0
    0 :: zeros (n - 1)
  else []

getAt(xs List[Int])(i Int) =
  match xs
    | [] -> 0
    | h :: t ->
      if i == 0
        h
      else getAt t (i - 1)

setAt(xs List[Int])(i Int)(v Int) =
  match xs
    | [] -> []
    | h :: t ->
      if i == 0
        v :: t
      else h :: setAt t (i - 1) v"""


def indent(lines):
    return [INDENT + line for line in lines]


def returns(node):
    return any(isinstance(n, ast.Return) for n in ast.walk(ast.Module([node], [])))


def typ(name):
    return {"s": "Str", "table": "List[Int]"}.get(name, "Int")


def unset(name):
    return "[]" if name == "table" else "0"


def bind(head, lines):
    """`head = value`, with a multi-line value indented under it."""
    if len(lines) == 1:
        return [f"{head} = {lines[0]}"]
    return [f"{head} =", *indent(lines)]


def let(names, value, later):
    """Bind the state, or yield the value itself when the block's answer is exactly that state."""
    pattern = names[0] if len(names) == 1 else "(" + ", ".join(names) + ")"
    if later == [pattern]:
        return value
    return bind(pattern if len(names) == 1 else "let " + pattern, value) + later


def otherwise(lines):
    """The `else` part: one line, an `else if` chain, or an indented block."""
    if len(lines) == 1 or lines[0].startswith("if "):
        return ["else " + lines[0], *lines[1:]]
    return ["else", *indent(lines)]


def conditional(test, yes, no):
    return [f"if {test}", *indent(yes), *otherwise(no)]


def arm(pattern, lines):
    if len(lines) == 1:
        return [f"  | {pattern} -> {lines[0]}"]
    return [f"  | {pattern} ->", *indent(indent(lines))]


class Kernel:
    def __init__(self, task, index):
        self.nodes = body(task)
        self.name = f"q{index}"
        self.arg = "n" if task in NUMERIC else "s"
        self.helpers = []
        self.serial = 0

    def fresh(self, base):
        self.serial += 1
        return f"{base}{self.serial}"

    def operand(self, node, parent, tight):
        text, mine = self.expr(node)
        return f"({text})" if mine < parent or tight and mine == parent else text

    def apply(self, function, *args):
        return " ".join([function, *(self.operand(a, ATOM, False) for a in args)]), APPLY

    def expr(self, node):
        """Text and binding strength of one value expression."""
        if isinstance(node, ast.Constant):
            return str(node.value), ATOM
        if isinstance(node, ast.Name):
            return "v" + node.id, ATOM
        if isinstance(node, ast.Call) and ast.unparse(node) == "len(s)":
            return "strLen vs", APPLY
        if isinstance(node, ast.Subscript):
            helper = "byteAt" if node.value.id == "s" else "getAt"
            return self.apply(helper, node.value, node.slice)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return "0 - " + self.operand(node.operand, 6, True), 6
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
            return self.apply("rem", node.left, node.right)
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left, op, right = node.left, node.ops[0], node.comparators[0]
        elif isinstance(node, ast.BinOp):
            left, op, right = node.left, node.op, node.right
        else:
            raise ValueError(ast.dump(node))
        text, mine = OPS[type(op)]
        compare = isinstance(node, ast.Compare)
        left = self.operand(left, mine, compare)
        return f"{left} {text} {self.operand(right, mine, True)}", mine

    def boolean(self, node):
        """A block yielding a Bool, evaluating `and`/`or` operands left to right only as far as C does."""
        if not isinstance(node, ast.BoolOp):
            return [self.expr(node)[0]]
        first, rest = node.values[0], node.values[1:]
        tail = rest[0] if len(rest) == 1 else ast.BoolOp(node.op, rest)
        before, test = self.test(first)
        if isinstance(node.op, ast.And):
            return before + conditional(test, self.boolean(tail), ["false"])
        return before + conditional(test, ["true"], self.boolean(tail))

    def test(self, node):
        """Bindings to place before a test, and the test's text."""
        if not isinstance(node, ast.BoolOp):
            return [], self.expr(node)[0]
        name = self.fresh("c")
        return bind(name, self.boolean(node)), name

    def assignment(self, st):
        """The name and value of one assignment statement."""
        target = st.target if isinstance(st, ast.AugAssign) else st.targets[0]
        if ast.unparse(st) == "table = [0] * 257":
            return "table", "zeros 257"
        value = st.value
        if isinstance(st, ast.AugAssign):
            value = ast.BinOp(target, st.op, value)
        if isinstance(target, ast.Subscript):
            return "table", self.apply("setAt", target.value, target.slice, value)[0]
        return target.id, self.expr(value)[0]

    def block(self, statements, env, end, parent):
        """Lines of a block yielding the kernel's answer (or a loop's state through `end`)."""
        if not statements:
            return [end(env)]
        st, *rest = statements
        if isinstance(st, ast.Return):
            return [parent(*self.expr(st.value))]
        if isinstance(st, ast.While):
            return self.loop(st, rest, env, end, parent)
        if isinstance(st, ast.If):
            return self.branch(st, rest, env, end, parent)
        name, value = self.assignment(st)
        return let(["v" + name], [value], self.block(rest, env | {name}, end, parent))

    def branch(self, st, rest, env, end, parent):
        before, test = self.test(st.test)
        if returns(st):
            yes = self.block(st.body + rest, env, end, parent)
            no = self.block(st.orelse + rest, env, end, parent)
            return before + conditional(test, yes, no)
        # Without a return, the if is an expression of the variables it changes.
        outputs = sorted(writes([st]) & live(rest, end.live))
        if not outputs:
            raise ValueError("an if with no live effect")

        def state(inner):
            values = [f"v{n}" if n in inner else unset(n) for n in outputs]
            return values[0] if len(values) == 1 else "(" + ", ".join(values) + ")"

        state.live = set(outputs)
        yes = self.block(st.body, env, state, parent)
        no = self.block(st.orelse, env, state, parent)
        later = self.block(rest, env | set(outputs), end, parent)
        return before + let(["v" + n for n in outputs], conditional(test, yes, no), later)

    def loop(self, node, rest, env, end, parent):
        """One while loop as a tail-recursive function returning the state live after it."""
        key = self.fresh(self.name + "w")
        outputs = sorted(writes(node.body) & live(rest, end.live))
        args = sorted(env & live([node], outputs))
        early = returns(node)
        if not outputs and not early:
            raise ValueError("a loop with no live effect")
        call = " ".join([key, *("v" + a for a in args)])

        def exit_loop(inner, answer=None):
            values = [f"v{n}" if answer is None and n in inner else unset(n) for n in outputs]
            if early:
                values.insert(0, "None" if answer is None else f"Some {answer}")
            return values[0] if len(values) == 1 else "(" + ", ".join(values) + ")"

        def again(_):
            return call

        def stop(text, level):
            return exit_loop(set(), text if level == ATOM else f"({text})")

        again.live = set(args)
        before, test = self.test(node.test)
        step = self.block(node.body, set(args), again, stop)
        code = before + conditional(test, step, [exit_loop(set(args))])
        signature = "".join(f"(v{a} {typ(a)})" for a in args)
        self.helpers.append("\n".join([f"{key}{signature} =", *indent(code)]))
        later = self.block(rest, env | set(outputs), end, parent)
        state = ["v" + n for n in outputs]
        if not early:
            return let(state, [call], later)
        answer = self.fresh("r")
        found = [f"Some {answer}", *("_" for _ in outputs)]
        missed = ["None", *state]
        if outputs:
            found, missed = (f"({', '.join(p)})" for p in (found, missed))
        else:
            found, missed = found[0], missed[0]
        return [f"match {call}", *arm(found, [parent(answer, ATOM)]), *arm(missed, later)]

    def render(self):
        def missing(_):
            raise ValueError(self.name)

        missing.live = set()
        lines = self.block(self.nodes, {self.arg}, missing, lambda text, _: text)
        head = f"{self.name}(v{self.arg} {typ(self.arg)}) ="
        main = f"{head} {lines[0]}" if len(lines) == 1 else "\n".join([head, *indent(lines)])
        return "\n\n".join([*self.helpers, main])


@cache
def kernels():
    return {task: Kernel(task, i).render() for i, task in enumerate(TASKS)}


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        arms.append(f"    | {i} -> q{i} {'(num a)' if task in NUMERIC else 'a'}")
    lines = "\n".join(arms)
    return f"""num(a Str) = maybeWithDefault 0 (strToInt a)

run(k Int)(a Str) =
  match k
{lines}
    | _ -> 0

each(k Int)(xs List[Str]) =
  match xs
    | [] -> 0
    | a :: rest ->
      _ = printfn (intToStr (run k a))
      each k rest

main() =
  match getArgs
    | [] -> 0
    | k :: rest -> each (num k) rest
"""


def project():
    """The F# entry's project, listing the three files lllc writes in compile order."""
    items = "".join(f'<Compile Include="{f}" />' for f in ("Prelude.fs", "Maybe.fs", "Suite.fs"))
    project = PROJECT.replace("</PropertyGroup>", "<RootNamespace>Suite</RootNamespace></PropertyGroup>")
    return project.replace("</Project>", f"<ItemGroup>{items}</ItemGroup></Project>")


def files():
    return {
        "Suite.lll": "\n\n".join([PRELUDE, *kernels().values(), driver()]),
        "Suite.fsproj": project(),
    }


def build(folder, tools):
    """Transpile with lllc, keep the F# entry's project over lllc's own, then the F# entry's build."""
    maybe = tools / STDLIB
    if sha256(maybe.read_bytes()).hexdigest() != STDLIB_DIGEST:
        raise ValueError(f"expected the v{VERSION} Std.Maybe at {maybe}")
    step([tools / TOOL, "build", "Suite.lll"], cwd=folder, env={"LL_STDLIB_PATH": str(maybe.parent)})
    (Path(folder) / "Suite.fsproj").write_text(project())
    from ..toolchains import NET  # imported here: toolchains loads this module

    step([SDK, *shlex.split(NET)[1:]], cwd=folder)
    return [shutil.which("dotnet"), ARTIFACT]
