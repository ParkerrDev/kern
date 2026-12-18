"""Omega by CathedralOS: emit the shared programs as one Omega project and build it natively.

Omega has no loop statement and no runtime-checked indexing, so each kernel is
written the way the bundled samples write algorithms: a `data` record holds the
tree's variables, the kernel machine creates it zero-initialized (which also
zeroes the scratch table), and every loop is a nested machine that takes the
record by `@mutable` reference and repeats through a tail `transition`. Code
after a loop sits in the loop machine's exit arm; when both arms of an `if` fall
through into code that holds a loop or a return, that code becomes one shared
nested machine instead of being copied. An `if` without loops or returns stays
a statement-level `match`. Every cycle is unranked, so those machines declare
`terminates?`, the documented opt-out.

Integers are `i64`. Plain operators must be proved not to overflow, which the
checker cannot do for these kernels, so every operation uses the Trapping form
(`+!`, `-!`, `*!`, `/!`, `%!`): truncating quotient and remainder, a trap on
overflow or a zero divisor. Indexing must be proved in bounds, so string bytes
are read through `byte`, table slots through `slot`, and `len(s)` is
`vs.length` (O(1)) where it is compared and `length(vs)` (a trapping u64 to
i64 conversion) in arithmetic; each helper crashes with `Trap` when its check
fails. `&&` and `||` short-circuit as in C.

The driver reads arguments with the system package's ProcessArgumentReader into
a 4096-byte buffer. The library has no positional integer parser and no integer
formatter, so the driver parses decimal digits and formats answers by hand.
`omega build` compiles a static native executable with its optimizer on, the
documented route for a published program; `omega run` would interpret it. The
source follows `omega source format`.
"""

import ast
from functools import cache
import re

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "OmegaCathedral"
DISPLAY = "Omega (CathedralOS)"
KEY = "omc"
NOTE = "The CathedralOS language named Omega, unrelated to the AienOS Omega entry. A static ELF with no libc, built by omega build."
VERSION = "0.1.0-alpha.6"
SOURCE = "https://github.com/CathedralOS/Omega"
REVISION = "1f637f429c3828bdaf7a2cb21bbcc8a3630395e7"
LICENSE = "MIT OR Apache-2.0"
TOOL = "omega-0.1.0-alpha.6-x86_64-unknown-linux-gnu/bin/omega"
DIGEST = "045581b3bb25e8c7664cb45569d70153428a64cb47bc145f4e5000db12a9dfcb"
ARTIFACT = "build/omega-program"
LAUNCH = ["./build/omega-program"]
RUN_ENV = {}

BINARY = {
    ast.Add: ("+!", 8),
    ast.Sub: ("-!", 8),
    ast.Mult: ("*!", 9),
    ast.FloorDiv: ("/!", 9),
    ast.Mod: ("%!", 9),
}
COMPARE = {
    ast.Eq: "==",
    ast.NotEq: "!=",
    ast.Lt: "<",
    ast.LtE: "<=",
    ast.Gt: ">",
    ast.GtE: ">=",
}
ATOM = 10
TRAPS = re.compile(r"[-+*/%]!|\b(byte|slot|length)\(")
CALLS = re.compile(r"\b([wj][0-9]+)\(")


def ends(stmts):
    """True when the statements never complete normally (every path returns)."""
    for st in stmts:
        if isinstance(st, ast.Return):
            return True
        if isinstance(st, ast.If) and ends(st.body) and ends(st.orelse):
            return True
    return False


def simple(st):
    return not any(isinstance(n, (ast.While, ast.Return)) for n in ast.walk(st))


def indent(lines, depth=1):
    return ["    " * depth + line if line else line for line in lines]


class Kernel:
    def __init__(self, task, index):
        self.task = task
        self.name = f"q{index}"
        self.record = f"Q{index}"
        self.numeric = task in NUMERIC
        self.machines = []
        self.serial = 0

    def var(self, name):
        return "vs" if name == "s" else "st.v" + name

    def expr(self, e, compared=False):
        """Return (text, precedence)."""
        if isinstance(e, ast.Constant):
            return str(e.value), ATOM
        if isinstance(e, ast.Name):
            return self.var(e.id), ATOM
        if isinstance(e, ast.UnaryOp):
            if isinstance(e.operand, ast.Constant):
                return f"-{e.operand.value}", ATOM
            return self.infix("-!", 8, ("0", ATOM), self.expr(e.operand)), 8
        if isinstance(e, ast.Call):
            return ("vs.length" if compared else "length(vs)"), ATOM
        if isinstance(e, ast.Subscript):
            i = self.expr(e.slice)[0]
            if e.value.id == "s":
                return f"byte(vs, {i})", ATOM
            return f"st.vtable[slot({i})]", ATOM
        if isinstance(e, ast.BinOp):
            sign, prec = BINARY[type(e.op)]
            return self.infix(sign, prec, self.expr(e.left), self.expr(e.right)), prec
        if isinstance(e, ast.Compare):
            left = self.expr(e.left, True)
            right = self.expr(e.comparators[0], True)
            return f"{left[0]} {COMPARE[type(e.ops[0])]} {right[0]}", 5
        if isinstance(e, ast.BoolOp):
            sign, prec = ("&&", 3) if isinstance(e.op, ast.And) else ("||", 2)
            parts = []
            for v in e.values:
                text, p = self.expr(v)
                parts.append(text if p > prec else f"({text})")
            return f" {sign} ".join(parts), prec
        raise ValueError(ast.dump(e))

    @staticmethod
    def infix(sign, prec, left, right):
        a = left[0] if left[1] >= prec else f"({left[0]})"
        b = right[0] if right[1] > prec else f"({right[0]})"
        return f"{a} {sign} {b}"

    def assign(self, st):
        target = st.target if isinstance(st, ast.AugAssign) else st.targets[0]
        if isinstance(target, ast.Name) and target.id == "table":
            return []
        value = st.value
        if isinstance(st, ast.AugAssign):
            value = ast.BinOp(target, st.op, st.value)
        return [f"{self.expr(target)[0]} = {self.expr(value)[0]};"]

    def statement(self, st):
        if isinstance(st, ast.If):
            lines = [f"match {self.expr(st.test)[0]} {{"]
            yes = [s for x in st.body for s in self.statement(x)]
            no = [s for x in st.orelse for s in self.statement(x)]
            lines += ["    true -> {", *indent(yes, 2), "    },"]
            lines += ["    false -> {", *indent(no, 2), "    }"] if no else ["    false -> {}"]
            return lines + ["};"]
        return self.assign(st)

    def call(self, name):
        args = ["st"] + ([] if self.numeric else ["vs"])
        return f"{name}({', '.join(args)})"

    def machine(self, kind, make):
        """Reserve a nested machine name now and fill its body from make(name)."""
        self.serial += 1
        name = f"{kind}{self.serial}"
        slot = [name, None]
        self.machines.append(slot)
        slot[1] = make(name)
        return name

    def seq(self, stmts, then):
        """Body lines that run stmts and then the continuation `then`."""
        lines = []
        for at, st in enumerate(stmts):
            rest = stmts[at + 1 :]
            if isinstance(st, ast.Return):
                return lines + [self.expr(st.value)[0]]
            if isinstance(st, ast.While):

                def loop(name, st=st, rest=rest):
                    again = lambda: [self.call(name)]
                    return self.branch(
                        st.test, self.seq(st.body, again), self.seq(rest, then)
                    )

                return lines + [self.call(self.machine("w", loop))]
            if isinstance(st, ast.If) and not simple(st):
                after = then
                if rest and not ends(st.body) and not ends(st.orelse):
                    join = self.machine("j", lambda name: self.seq(rest, then))
                    after = lambda: [self.call(join)]
                elif rest:
                    after = lambda: self.seq(rest, then)
                return lines + self.branch(
                    st.test, self.seq(st.body, after), self.seq(st.orelse, after)
                )
            lines += self.statement(st)
        return lines + then()

    def branch(self, test, yes, no):
        def arm(label, code, last):
            comma = "" if last else ","
            if len(code) == 1:
                return [f"    {label} -> {code[0]}{comma}"]
            return [f"    {label} -> {{", *indent(code, 2), "    }" + comma]

        head = f"transition {self.expr(test)[0]} {{"
        return [head, *arm("true", yes, False), *arm("false", no, True), "}"]

    def flags(self, bodies):
        """Clauses per machine: terminates? when it can reach a cycle, crashes? Trap when it can trap."""
        calls = {m: set(CALLS.findall("\n".join(b))) for m, b in bodies.items()}
        reach = {}
        for m in bodies:
            seen, todo = set(), list(calls[m])
            while todo:
                n = todo.pop()
                if n not in seen:
                    seen.add(n)
                    todo.extend(calls[n])
            reach[m] = seen
        cyclic = {m for m in bodies if m in reach[m]}
        out = {}
        for m, b in bodies.items():
            span = {m} | reach[m]
            loops = bool(span & cyclic)
            traps = any(TRAPS.search("\n".join(bodies[n])) for n in span)
            out[m] = (["terminates?"] if loops else []) + (["crashes? Trap"] if traps else [])
        return out

    def missing(self):
        raise ValueError(f"{self.task} can fall off its end")

    def render(self):
        nodes = body(self.task)
        root = self.seq(nodes, self.missing)
        found = [
            n
            for n in ast.walk(ast.Module(body=nodes, type_ignores=[]))
            if isinstance(n, ast.Name) and n.id not in ("s", "len")
        ]
        names = []
        for n in sorted(found, key=lambda n: (n.lineno, n.col_offset)):
            if n.id not in names:
                names.append(n.id)
        if self.numeric:
            names = ["n"] + [n for n in names if n != "n"]
        fields = [f"    v{n}: {'[i64; 257]' if n == 'table' else 'i64'};" for n in names]
        bodies = {self.name: root, **{m: b for m, b in self.machines}}
        flags = self.flags(bodies)
        param = "vn: i64" if self.numeric else "vs: @[u8]"
        start = ["mutable st: " + self.record + ";"] + (["st.vn = vn;"] if self.numeric else [])
        first = [re.sub(r"\b([wj][0-9]+)\(st\b", r"\1(@mutable st", line) for line in root]
        lines = [f"data {self.record} {{", *fields, "}", ""]
        lines += [f"machine {self.name}(", f"    {param}", ") -> i64"]
        lines += indent(flags[self.name]) + ["{"] + indent(start + first)
        state = f"st: @mutable {self.record}" + ("" if self.numeric else ",")
        for m, b in self.machines:
            lines += indent([f"machine {m}(", f"    {state}"])
            lines += indent(["    vs: @[u8]"] if not self.numeric else [])
            lines += indent([") -> i64", *indent(flags[m]), "{", *indent(b), "}"])
        return "\n".join(lines + ["}"])


@cache
def kernels():
    return {t: Kernel(t, i).render() for i, t in enumerate(TASKS)}


HELPERS = """use {omega}/language/core/authority/process_authority.omg;
use {omega}/language/core/numeric/numeric_conversion.omg;
use {system}/arguments.omg;
use {system}/console.omg;

machine byte(
    bytes: @[u8],
    index: i64
) -> i64
    crashes? Trap
{
    transition index >= 0 && index < bytes.length {
        true -> bytes[index] as i64,
        false -> {
            crash Trap;
        }
    }
}

machine length(
    bytes: @[u8]
) -> i64
    crashes? Trap
{
    |numeric_conversion|::narrow_u64_to_i64_trapping(bytes.length)
}

machine slot(
    index: i64
) -> i64
    ensures result >= 0 && result < 257
    crashes? Trap
{
    transition index >= 0 && index < 257 {
        true -> index,
        false -> {
            crash Trap;
        }
    }
}
"""

DRIVER = """
machine parse(
    bytes: @[u8],
    index: u64,
    value: i64
) -> i64
    requires index <= bytes.length
    terminates by bytes.length - index
    crashes? Trap
{
    transition index < bytes.length {
        true -> parse(bytes, index + 1, value *! 10 +! ((bytes[index] as i64) -! 48)),
        false -> value
    }
}

machine run(
    k: i64,
    a: @[u8]
) -> i64
    terminates?
    crashes? Trap
{
    transition k {
CASES
        _ -> 0
    }
}

machine digits(
    out: @mutable [u8],
    pos: u64,
    x: u64,
    negative: bool
) -> u64
    requires pos <= out.length
    terminates by pos
{
    transition pos > 0 {
        true -> {
            out[pos - 1] = ((x % 10) +% 48) as u8;
            transition x >= 10 {
                true -> digits(out, pos - 1, x / 10, negative),
                false -> sign(out, pos - 1, negative)
            }
        },
        false -> pos
    }
}

machine sign(
    out: @mutable [u8],
    pos: u64,
    negative: bool
) -> u64
    requires pos <= out.length
{
    transition negative && pos > 0 {
        true -> {
            out[pos - 1] = 45;
            pos - 1
        },
        false -> pos
    }
}

machine print(
    value: i64
)
    reaches |process_authority|::StandardOutput
{
    mutable out: [u8; 24];
    let bits: u64 = |numeric_conversion|::narrow_i64_to_u64_wrapping(value);
    let magnitude: u64 = match value < 0 {
        true -> 0 -% bits,
        false -> bits
    };
    let start: u64 = digits(@mutable out[..], 24, magnitude, value < 0);
    transition start <= 24 {
        true -> |console|::Console::write_line(@out[start..24]),
        false -> {}
    }
}

machine each(
    k: i64,
    index: u64
)
    terminates?
    crashes? Trap
    reaches |process_authority|::StandardOutput + |process_authority|::ProcessArguments
{
    mutable buf: [u8; 4096];
    let next: |arguments|::ArgumentRead = |arguments|::ProcessArgumentReader::read_argument(index, @mutable buf[..]);
    transition next {
        |arguments|::ArgumentRead::Ok { length } ->
            match length <= 4096 {
                true -> {
                    print(run(k, @buf[0..length]));
                    each(k, index +! 1)
                },
                false -> {}
            },
        _ -> {}
    }
}

public machine start()
    terminates?
    crashes? Trap
    reaches |process_authority|::StandardOutput + |process_authority|::ProcessArguments
{
    mutable buf: [u8; 4096];
    let first: |arguments|::ArgumentRead = |arguments|::ProcessArgumentReader::read_argument(1, @mutable buf[..]);
    transition first {
        |arguments|::ArgumentRead::Ok { length } ->
            match length <= 4096 {
                true -> each(parse(@buf[0..length], 0, 0), 2),
                false -> {}
            },
        _ -> {}
    }
}
"""

BUILD = """use main.omg as app;
use {omega}/build/dependency.omg;
use {omega}/language/core/authority/process_authority.omg;

machine build(
    plan: @mutable BuildPlan
) {
    plan.product = BuildProduct::Application { name: "suite" };
    let system: DependencyDescription = |dependency|::from_source(Source::Bundled { name: "system" });
    let allowed: [BoundaryServiceReference; 2] = [
        Build::service::<|process_authority|::StandardOutput>(plan),
        Build::service::<|process_authority|::ProcessArguments>(plan)
    ];
    _ = |dependency|::add(plan, system, @allowed[..]);
    Build::bind(plan, linux_x86_64::ProgramEntry, |app|::start);
}
"""


def files():
    cases = [
        f"        {i} -> q{i}({'parse(a, 0, 0)' if t in NUMERIC else 'a'}),"
        for i, t in enumerate(TASKS)
    ]
    main = HELPERS + "\n" + "\n\n".join(kernels().values()) + "\n" + DRIVER
    return {"main.omg": main.replace("CASES", "\n".join(cases)), "build.omg": BUILD}


def build(folder, tools):
    """`omega build` with the package cache kept inside the build folder."""
    env = {"OMEGA_CACHE_DIR": str(folder / "cache")}
    step([tools / TOOL, "build", "--offline", "build.omg"], cwd=folder, env=env)
    return [ARTIFACT]
