"""Quod: the shared trees as one Quod program, proved with Z3, then built to Rust.

Quod requires an `invariant` and a `decreases` clause on every loop. The
emitter writes `invariant true`, and a measure read off the loop's guard: the
distance between the two sides of the first ordering comparison (`b - a` for
`a < b` or `a <= b`, `a - b` for `a > b` or `a >= b`), or, for an `==` or `!=`
guard, the guard's variable that the body steps, negated when it counts up.
Many kernels cannot be proved from these (input-dependent indices, collatz),
and Quod offers no unchecked measure. `quod run` runs only a program whose
every obligation is proved, so the documented opt-out is used uniformly:
`quod build --runtime-checks` builds anyway and turns the unproved contracts
into run-time assertions (each `invariant true` is a no-op). Since some
kernels never prove, Quod also checks at run time the contracts of everything
they reach through the driver (`run`, `main`, `strings.parse_int`,
`int_to_string`, `join`): that cost is the opt-out's own. The build keeps the
default 300 s proof budget; obligations it leaves unattempted only add more
no-op invariant checks. The proofs run at build time only.

The program is built the way Quod's own compiler is shipped: `quod build
--target rust` (the default `--int 64`, a checked 64-bit int that panics on
overflow), plus a host `main.rs` of a few lines that hands the generated
`main` its arguments and a `console::Console::new()`, and `cargo build
--release`. Generated targets have no entry point of their own.

Kernels follow the style of the official examples (2-space indent, no
compound assignment, a final expression for the last return). A string is a
`seq<char>` read as `code(vs[i])`; `len` is O(1) and stays inline. The
scratch table is a `seq<int>` from a `zeros` helper that pushes 257 zeros, and
a write is the functional update `t = t[..i] + [x] + t[i + 1..]`. `/` and `%`
are Euclidean; the fixtures keep operands where that agrees with C. `&&` and
`||` short-circuit. The driver parses with `strings.is_int`/`parse_int`,
collects the answers and writes them with one `console.say`.
"""

import ast
from functools import cache
import shutil

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "Quod"
KEY = "quod"
NOTE = "Generates Rust and builds it with cargo. Quod cannot prove most kernels, so it uses its documented runtime-checks route, which turns unproved contracts into checks."
VERSION = "1.4.0"
SOURCE = "https://github.com/quod-lang/quodlang"
REVISION = "f8bcbc4026d5d563da5513deef38f1c37bef30c7"
LICENSE = "Apache-2.0"
TOOL = "quod-1.4.0-linux-x64/quod"
DIGEST = "8a7bdcb1f39647800f806b6486b51854cda9a35296a59ebf93279435eb91d039"
ARTIFACT = "suite"
LAUNCH = ["./suite"]
RUN_ENV = {}

INDENT = "  "
OR, AND, CMP, ADD, MUL, UNARY, ATOM = range(1, 8)
BINARY = {
    ast.Add: ("+", ADD),
    ast.Sub: ("-", ADD),
    ast.Mult: ("*", MUL),
    ast.FloorDiv: ("/", MUL),
    ast.Mod: ("%", MUL),
    ast.Eq: ("==", CMP),
    ast.NotEq: ("!=", CMP),
    ast.Lt: ("<", CMP),
    ast.LtE: ("<=", CMP),
    ast.Gt: (">", CMP),
    ast.GtE: (">=", CMP),
    ast.And: ("&&", AND),
    ast.Or: ("||", OR),
}


def infix(op, left, right):
    """Join two operands; comparisons chain in Quod, so they never nest bare."""
    sign, prec = BINARY[op]
    a = left[0] if left[1] > prec or (left[1] == prec and prec != CMP) else f"({left[0]})"
    b = right[0] if right[1] > prec else f"({right[0]})"
    return f"{a} {sign} {b}", prec


def stepped(loop):
    """Names the loop body assigns, each with the operator of its last update."""
    out = {}
    for node in ast.walk(ast.Module(body=loop.body, type_ignores=[])):
        if isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name):
            out[node.target.id] = type(node.op)
        elif isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            out[node.targets[0].id] = ast.Assign
    return out


class Kernel:
    def __init__(self, task):
        self.task = task
        self.lines = []
        self.scopes = [{}]

    def expr(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value), ATOM
        if isinstance(node, ast.Name):
            return "v" + node.id, ATOM
        if isinstance(node, ast.Call):
            if ast.unparse(node) != "len(s)":
                raise ValueError(ast.dump(node))
            return "len(vs)", ATOM
        if isinstance(node, ast.Subscript):
            at = self.expr(node.slice)[0]
            if node.value.id == "table":
                return f"vtable[{at}]", ATOM
            return f"code(vs[{at}])", ATOM
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            text, prec = self.expr(node.operand)
            return ("-" + text if prec == ATOM else f"-({text})"), UNARY
        if isinstance(node, ast.BinOp):
            return infix(type(node.op), self.expr(node.left), self.expr(node.right))
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            return infix(type(node.ops[0]), self.expr(node.left), self.expr(node.comparators[0]))
        if isinstance(node, ast.BoolOp):
            out = self.expr(node.values[0])
            for value in node.values[1:]:
                out = infix(type(node.op), out, self.expr(value))
            return out
        raise ValueError(ast.dump(node))

    def measure(self, loop):
        """The loop's `decreases`: read off its guard, as the module docstring says."""
        tests = loop.test.values if isinstance(loop.test, ast.BoolOp) else [loop.test]
        for test in tests:
            op = type(test.ops[0]) if isinstance(test, ast.Compare) else None
            if op in (ast.Lt, ast.LtE, ast.Gt, ast.GtE):
                high, low = (test.comparators[0], test.left) if op in (ast.Lt, ast.LtE) else (test.left, test.comparators[0])
                if isinstance(low, ast.Constant) and low.value == 0:
                    return self.expr(high)[0]
                return infix(ast.Sub, self.expr(high), self.expr(low))[0]
        steps = stepped(loop)
        for node in ast.walk(loop.test):
            if isinstance(node, ast.Name) and node.id in steps:
                return ("-v" if steps[node.id] is ast.Add else "v") + node.id
        raise ValueError(ast.unparse(loop.test))

    def put(self, depth, text):
        self.lines.append([INDENT * depth, text])

    def assign(self, depth, name, value):
        for scope in reversed(self.scopes):
            if name in scope:
                scope[name][1] = "let mut "
                self.put(depth, f"{name} = {value};")
                return
        line = [INDENT * depth, "let ", f"{name} = {value};"]
        self.scopes[-1][name] = line
        self.lines.append(line)

    def store(self, depth, target, value):
        """A table write, as Quod's functional update of a sequence."""
        index = target.slice
        if isinstance(index, ast.Constant):
            at, after = str(index.value), str(index.value + 1)
        else:
            at = self.expr(index)[0]
            if not isinstance(index, ast.Name):
                self.put(depth, f"let at = {at};")
                at = "at"
            after = f"{at} + 1"
        self.put(depth, f"vtable = vtable[..{at}] + [{value}] + vtable[{after}..];")

    def nested(self, depth, statements):
        self.scopes.append({})
        self.block(depth + 1, statements, False)
        self.scopes.pop()

    def branch(self, depth, st, head):
        self.put(depth, f"{head}{self.expr(st.test)[0]} {{")
        self.nested(depth, st.body)
        if len(st.orelse) == 1 and isinstance(st.orelse[0], ast.If):
            self.branch(depth, st.orelse[0], "} else if ")
            return
        if st.orelse:
            self.put(depth, "} else {")
            self.nested(depth, st.orelse)
        self.put(depth, "}")

    def block(self, depth, statements, top):
        for i, st in enumerate(statements):
            if isinstance(st, ast.Return):
                value = self.expr(st.value)[0]
                self.put(depth, value if top and i == len(statements) - 1 else f"return {value};")
            elif isinstance(st, ast.Assign) and ast.unparse(st.targets[0]) == "table":
                self.put(depth, "let mut vtable = zeros(257);")
            elif isinstance(st, ast.Assign) and isinstance(st.targets[0], ast.Subscript):
                self.store(depth, st.targets[0], self.expr(st.value)[0])
            elif isinstance(st, ast.Assign):
                self.assign(depth, "v" + st.targets[0].id, self.expr(st.value)[0])
            elif isinstance(st, ast.AugAssign) and isinstance(st.target, ast.Subscript):
                value = infix(type(st.op), self.expr(st.target), self.expr(st.value))[0]
                self.store(depth, st.target, value)
            elif isinstance(st, ast.AugAssign):
                value = infix(type(st.op), self.expr(st.target), self.expr(st.value))[0]
                self.assign(depth, "v" + st.target.id, value)
            elif isinstance(st, ast.If):
                self.branch(depth, st, "if ")
            elif isinstance(st, ast.While):
                self.put(depth, f"while {self.expr(st.test)[0]}")
                self.put(depth + 1, "invariant true")
                self.put(depth + 1, f"decreases {self.measure(st)}")
                self.put(depth, "{")
                self.nested(depth, st.body)
                self.put(depth, "}")
            else:
                raise ValueError(ast.dump(st))

    def render(self):
        name = "q" + str(list(TASKS).index(self.task))
        param = "vn: int" if self.task in NUMERIC else "vs: string"
        self.block(1, body(self.task), True)
        lines = ["".join(line) for line in self.lines]
        return "\n".join([f"fn {name}({param}) -> int {{", *lines, "}"])


@cache
def kernels():
    return {t: Kernel(t).render() for t in TASKS}


ZEROS = """fn zeros(n: int) -> seq<int> {
  let mut t: seq<int> = [];
  while len(t) < n
    invariant true
    decreases n - len(t)
  {
    t = t + [0];
  }
  t
}"""

NUMBER = """fn number(a: string) -> int {
  if strings.is_int(a) { strings.parse_int(a) } else { 0 }
}"""

MAIN = """fn main(args: seq<string>, c: console.Console) -> console.Console {
  let mut out: seq<string> = [];
  if len(args) > 0 {
    let k = number(args[0]);
    let mut i = 1;
    while i < len(args)
      invariant 1 <= i
      decreases len(args) - i
    {
      out = out + [strings.int_to_string(run(k, args[i]))];
      i = i + 1;
    }
  }
  if len(out) > 0 { console.say(c, strings.join(out, "\\n")) } else { c }
}"""

HOST = """mod console;
mod option;
mod strings;
mod suite;

fn main() {
    let args = std::env::args().skip(1).map(|a| a.chars().collect()).collect();
    suite::main(&args, &console::Console::new());
}
"""

CARGO = """[package]
name = "suite"
version = "0.1.0"
edition = "2021"

[[bin]]
name = "suite"
path = "main.rs"
"""


def dispatch():
    arms = []
    for i, t in enumerate(TASKS):
        arg = "number(a)" if t in NUMERIC else "a"
        arms.append(f"  if k == {i} {{\n    return q{i}({arg});\n  }}")
    return "fn run(k: int, a: string) -> int {\n" + "\n".join(arms) + "\n  0\n}"


def files():
    parts = ["import console\nimport strings", ZEROS, *kernels().values(), NUMBER, dispatch(), MAIN]
    return {"suite.quod": "\n\n".join(parts) + "\n", "main.rs": HOST, "Cargo.toml": CARGO}


def build(folder, tools):
    """Prove with --runtime-checks, generate Rust beside the host, then a release build."""
    step([tools / TOOL, "build", "suite.quod", "--target", "rust", "--runtime-checks", "-o", "."], cwd=folder)
    step(["cargo", "build", "--release", "--offline"], cwd=folder)
    shutil.copy2(folder / "target/release/suite", folder / ARTIFACT)
    shutil.rmtree(folder / "target")
    return [ARTIFACT]
