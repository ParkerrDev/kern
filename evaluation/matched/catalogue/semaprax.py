"""SEMAPRAX: the shared trees as SEMAPRAX functions in a native stdin command project.

Every native SEMAPRAX command accepts at most 16 process arguments (the fixed
SPX_COMMAND_ARGUMENT_LIMIT_V1 of its C runtime, in the single-file and every
Project route), so k plus 160 inputs cannot arrive in argv. The documented
way to take more input is a Project command that streams stdin (the
`stdin-stream-text` template: profile `language-command-io.stream-text.v1`,
input `argv-utf8+stdin-stream.v1`), so INPUT is stdin. The command reads every
chunk into one String, takes k from the first line, runs the kernel on each
later line through a `match` on k, gathers the answers in one String and
writes it once (direct writes inside loops are refused, SPX-T269). Numeric
inputs are parsed by `string_to_i64`.

Kernels are private helpers over `i64` or an owned `string`, read with
`string_byte_at` and `string_len` (a stored length, so it stays inline).
`&&` and `||` short-circuit, `/` and `%` truncate and i64 overflow traps.
Projects refuse `return`, `break` and `continue` inside loops (SPX-G410; the
generated AGENTS.md says a body has no `return`), so an early return inside a
loop sets `answer` and `done`, every loop that holds one also tests `!done`
first, and what follows it in its block runs only when it was not taken
(`else` after a guard, `if !done` otherwise); after such a loop the function's
value is `if done { answer } else { rest }`. A top-level guard is the value
`if c { x } else { rest }`, which is what `semaprax fmt` turns it into.
Command helpers cannot return a `Vec`, so the scratch table is built in
place, `vec_with_capacity` and a `vec_push` loop of 257 zeros, then read with
`vec_get` and replaced by `vec_set` with `usize_from_i64` indices. `vec_set`
consumes the table, so a written value that reads the table is bound to
`cell` first; the checker also refuses a table write whose index or value
reads the input string (SPX-H006), so those operands are bound to `slot` and
`cell` too. There is no compound assignment (SPX-P201), so `x += y` is
`x = x + y`. The layout is exactly what `semaprax fmt` prints, which the
project check requires: each `if` statement and everything inside it on one
line. The project is built natively (C11 through clang -O2), the documented
route for commands.
"""

import ast

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "SEMAPRAX"
KEY = "semaprax"
NOTE = "Compiles to C11. Reads its inputs on stdin, because native commands take at most 16 arguments."
VERSION = "0.10.1"
SOURCE = "https://github.com/wavect/semaprax"
REVISION = "d3fa1dab70a5e900e6b0c8e69c17ae3a0f51c4cd"
LICENSE = "Apache-2.0"
TOOL = "semaprax"
DIGEST = "ce3cee67e90292109ec66a1ce7dd1fed2d8b98192ca08d4b045c066bc9cd8f59"
ARTIFACT = "suite"
LAUNCH = ["./suite"]
RUN_ENV = {}
INPUT = "stdin"

OPS = {
    ast.Add: ("+", 5),
    ast.Sub: ("-", 5),
    ast.Mult: ("*", 6),
    ast.FloorDiv: ("/", 6),
    ast.Mod: ("%", 6),
    ast.Lt: ("<", 4),
    ast.LtE: ("<=", 4),
    ast.Gt: (">", 4),
    ast.GtE: (">=", 4),
    ast.Eq: ("==", 4),
    ast.NotEq: ("!=", 4),
    ast.And: ("&&", 2),
    ast.Or: ("||", 1),
}
ATOM = 8
INDENT = "    "


def count(node, name):
    return sum(isinstance(n, ast.Name) and n.id == name for n in ast.walk(node))


def written(node):
    """The variable an assignment changes (the table for an element write)."""
    target = node.targets[0] if isinstance(node, ast.Assign) else node.target
    return target.id if isinstance(target, ast.Name) else target.value.id


def blocks(statements):
    yield statements
    for st in statements:
        for field in ("body", "orelse"):
            if getattr(st, field, None):
                yield from blocks(getattr(st, field))


def returns(node):
    return any(isinstance(n, ast.Return) for n in ast.walk(node))


def exits(node):
    """Whether a statement holds a loop that returns early."""
    return any(isinstance(n, ast.While) and returns(n) for n in ast.walk(node))


def guard(st):
    return isinstance(st, ast.If) and not st.orelse and isinstance(st.body[-1], ast.Return)


class Emitter:
    def __init__(self, task):
        self.name = "q" + str(list(TASKS).index(task))
        self.arg = "n" if task in NUMERIC else "s"
        self.nodes = body(task)
        self.declare = self.declarations()

    def declarations(self):
        """Declare each variable where it is first assigned in the innermost block holding all its uses."""
        names = {n.id for s in self.nodes for n in ast.walk(s) if isinstance(n, ast.Name)}
        out = {}
        for name in names - {self.arg, "len"}:
            total = sum(count(s, name) for s in self.nodes)
            home = [b for b in blocks(self.nodes) if sum(count(s, name) for s in b) == total][-1]
            first = next(s for s in home if count(s, name))
            if not (isinstance(first, ast.Assign) and ast.unparse(first.targets[0]) == name):
                raise ValueError(f"{self.name}: {name} is used before its declaration")
            if count(first.value, name):
                raise ValueError(f"{self.name}: {name} is read in its own declaration")
            writes = sum(
                isinstance(n, (ast.Assign, ast.AugAssign)) and written(n) == name
                for s in self.nodes
                for n in ast.walk(s)
            )
            out[id(first)] = "let mut" if writes > 1 or name == "table" else "let"
        return out

    def expr(self, node):
        """Render an expression and its precedence."""
        if isinstance(node, ast.Constant):
            return str(node.value), ATOM
        if isinstance(node, ast.Name):
            return "v" + node.id, ATOM
        if isinstance(node, ast.Subscript):
            index = self.expr(node.slice)[0]
            if node.value.id == "s":
                return f"string_byte_at(vs, {index})", ATOM
            return f"vec_get<i64>(vtable, usize_from_i64({index}))", ATOM
        if isinstance(node, ast.Call):
            return "string_len(vs)", ATOM
        if isinstance(node, ast.UnaryOp):
            return "-" + self.wrap(node.operand, ATOM), 7
        if isinstance(node, ast.BoolOp):
            op, rank = OPS[type(node.op)]
            return f" {op} ".join(self.wrap(v, rank + 1) for v in node.values), rank
        if isinstance(node, ast.Compare):
            op, left, right = node.ops[0], node.left, node.comparators[0]
        else:
            op, left, right = node.op, node.left, node.right
        text, rank = OPS[type(op)]
        return f"{self.wrap(left, rank)} {text} {self.wrap(right, rank + 1)}", rank

    def wrap(self, node, least):
        text, rank = self.expr(node)
        return text if rank >= least else f"({text})"

    def condition(self, st):
        """A loop that can return early also stops once `done` is set, before its own test."""
        if not returns(st):
            return self.expr(st.test)[0]
        test = st.test
        if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.And):
            return "!done && " + self.expr(test)[0]
        return "!done && " + self.wrap(test, 3)

    def store(self, target, value, node):
        """One assignment as statements; a table write stages operands that read the table or the input."""
        if isinstance(target, ast.Name):
            return [f"v{target.id} = {value};"]
        if count(target.slice, "table"):
            raise ValueError(f"{self.name}: the table indexes itself")
        index, out = self.expr(target.slice)[0], []
        if count(target.slice, "s"):
            out.append(f"let slot = {index};")
            index = "slot"
        if count(node, "table") or count(node, "s"):
            out.append(f"let cell = {value};")
            value = "cell"
        return [*out, f"vtable = vec_set<i64>(vtable, usize_from_i64({index}), {value});"]

    def items(self, st, looped):
        """A statement as items: statement text, or a ("while", test, items) loop."""
        if isinstance(st, ast.Return):
            if not looped:
                raise ValueError(f"{self.name}: unexpected return outside a loop")
            return [f"answer = {self.expr(st.value)[0]};", "done = true;"]
        if isinstance(st, ast.While):
            return [("while", self.condition(st), self.block(st.body, True))]
        if isinstance(st, ast.If):
            text = f"if {self.expr(st.test)[0]} {{ {self.inline(st.body, looped)} }}"
            return [text + (f" else {{ {self.inline(st.orelse, looped)} }}" if st.orelse else "")]
        if isinstance(st, ast.AugAssign):
            text, rank = OPS[type(st.op)]
            value = f"{self.wrap(st.target, rank)} {text} {self.wrap(st.value, rank + 1)}"
            return self.store(st.target, value, st)
        target, value = st.targets[0], st.value
        if isinstance(value, ast.BinOp) and isinstance(value.left, ast.List):
            size = value.right.value
            fill = ("while", f"vec_len<i64>(vtable) < {size}usize", ["vtable = vec_push<i64>(vtable, 0);"])
            return [f"let mut vtable = vec_with_capacity<i64>({size}usize);", fill]
        if id(st) in self.declare:
            return [f"{self.declare[id(st)]} v{target.id} = {self.expr(value)[0]};"]
        return self.store(target, self.expr(value)[0], value)

    def block(self, statements, looped):
        """Items of a block; inside a loop, what follows an early return runs only if it was not taken."""
        out = []
        for i, st in enumerate(statements):
            rest = statements[i + 1 :]
            if not (looped and rest and returns(st)):
                out += self.items(st, looped)
                continue
            if guard(st):
                taken = self.inline(st.body, True)
                return [*out, f"if {self.expr(st.test)[0]} {{ {taken} }} else {{ {self.inline(rest, True)} }}"]
            return [*out, *self.items(st, True), f"if !done {{ {self.inline(rest, True)} }}"]
        return out

    def flat(self, item):
        if isinstance(item, str):
            return item
        _, test, inner = item
        return f"while {test} {{ {' '.join(self.flat(i) for i in inner)} 0 }}"

    def inline(self, statements, looped):
        """Statements on one line, the way fmt writes the inside of an `if`."""
        return " ".join(self.flat(i) for i in self.block(statements, looped))

    def lines(self, items, depth):
        """Items one per line, the way fmt writes function and loop bodies."""
        pad = INDENT * depth
        out = []
        for item in items:
            if isinstance(item, str):
                out.append(pad + item)
                continue
            _, test, inner = item
            out += [f"{pad}while {test} {{", *self.lines(inner, depth + 1), f"{pad}{INDENT}0", f"{pad}}}"]
        return out

    def split(self, statements):
        """A function body as the statements fmt keeps on their own lines, then its value.

        A top-level guard becomes `if c { x } else { rest }`, as fmt writes it, and
        the rest of a body after a loop that can return early is chosen by `done`.
        """
        for i, st in enumerate(statements[:-1]):
            rest = statements[i + 1 :]
            if exits(st):
                return statements[: i + 1], f"if done {{ answer }} else {{ {self.tail(rest)} }}"
            if returns(st):
                if not guard(st):
                    raise ValueError(f"{self.name}: unexpected top-level return shape")
                then = " ".join([self.inline(st.body[:-1], False), self.expr(st.body[-1].value)[0]]).strip()
                return statements[:i], f"if {self.expr(st.test)[0]} {{ {then} }} else {{ {self.tail(rest)} }}"
        return statements[:-1], self.expr(statements[-1].value)[0]

    def tail(self, statements):
        before, value = self.split(statements)
        return " ".join([self.inline(before, False), value]).strip()

    def render(self):
        param = "vn: i64" if self.arg == "n" else "vs: string"
        before, value = self.split(self.nodes)
        lines = self.lines([i for st in before for i in self.items(st, False)], 1)
        if exits(ast.Module(self.nodes, [])):
            lines[:0] = [INDENT + "let mut done = false;", INDENT + "let mut answer = 0;"]
        return "\n".join(
            [
                f'@id("suite.{self.name}")',
                f"fn {self.name}({param}) -> i64",
                "{",
                *lines,
                INDENT + value,
                "}",
            ]
        )


def kernels():
    return {t: Emitter(t).render() for t in TASKS}


MANIFEST = """schema = "semaprax.manifest.v1"

[package]
name = "suite"
version = "0.1.0"
profile = "language-command-io.stream-text.v1"

[modules]
entry = "suite.app"
sources = ["app.spx", "tests.spx"]
tests = ["suite.tests"]

[exports]
web = ["suite.command"]

[command]
function = "suite.command"
input = "argv-utf8+stdin-stream.v1"

[capabilities]
required = ["process.args.read", "process.stderr.write", "process.stdin.read", "process.stdout.write"]
"""

HEAD = """module suite.app;

permit { process.args.read, process.stderr.write, process.stdin.read, process.stdout.write }
"""

COMMAND = """@id("suite.number")
fn number(line: string) -> i64
{
    match string_to_i64(line) { Option::Some { value } => value, Option::None {} => 0, }
}

@id("suite.run")
fn run(k: i64, line: string) -> i64
{
    match k { %s, _ => 0, }
}

@id("suite.command")
fn command() -> i64
    uses { process.stdin.read, process.stdout.write }
{
    let mut text = "";
    let mut reader = stdin_stream_open();
    while !stdin_stream_eof(reader) {
        text = string_concat(text, { let chunk = stdin_stream_chunk(reader); string_from_utf8(chunk) });
        reader = stdin_stream_next(reader);
        0
    }
    let first = string_find(text, "\\n", 0);
    let k = number(string_slice(text, 0, first));
    let mut start = first + 1;
    let mut out = "";
    while start < string_len(text) {
        let end = string_find(text, "\\n", start);
        out = string_concat(out, string_from_i64(run(k, string_slice(text, start, end))));
        out = string_concat(out, "\\n");
        start = end + 1;
        0
    }
    let view = string_as_str(out);
    let written = stdout_write(str_as_bytes(view));
    0
}

@id("suite.app.main")
fn main() -> i64
{
    0
}
"""

TESTS = """module suite.tests;

@id("suite.tests.main")
fn main() -> i64
{
    0
}
"""


def driver():
    arms = ", ".join(
        f"{i} => q{i}(number(line))" if t in NUMERIC else f"{i} => q{i}(line)" for i, t in enumerate(TASKS)
    )
    return COMMAND % arms


def files():
    app = "\n".join([HEAD, *(k + "\n" for k in kernels().values()), driver()])
    return {"semaprax.toml": MANIFEST, "app.spx": app, "tests.spx": TESTS}


def build(folder, tools):
    """Check the project (which also requires canonical source) and build the native command."""
    semaprax = str(tools / TOOL)
    step([semaprax, "fmt", "app.spx", "--check"], cwd=folder)
    step([semaprax, "check", "."], cwd=folder)
    step([semaprax, "build", "--manifest-path", "semaprax.toml", "--target", "native", "--output", ARTIFACT], cwd=folder)
    return [ARTIFACT]
