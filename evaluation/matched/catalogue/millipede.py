"""Millipede: the shared trees as `mp def` functions over Int64 in one Lean module.

Millipede is a Lean 4 embedded language whose own compiler writes the static
executable. It has no `while`: every loop is a `for` over a range with a bound
known before the program runs. Each tree `while c` therefore becomes
`for _ in 0...<sizeMax do` whose body starts with `if !(c) then break`, one
uniform rule: `sizeMax` (2^32 - 1) is the language's documented largest size,
so it is the largest bound a loop counter can have. `return` inside a loop
is the language's own early exit. Values are `Int64` with the plain operators
(`/` and `%` truncate, as in C), `&&` and `||` short-circuit, and the scratch
table is a mutable `Arr Int64 257`. A string is a byte slice `&[UInt8]`, whose
`len` is O(1), so `len(s)` stays inline. Indices are sizes, so `s[i]` and
`table[i]` convert the index with `.toUsize`. Variables are bound with `let`
at their first assignment and `let mut` when they are set again.

Millipede has no unary minus on a variable (only negative numerals), so `-x`
is written `0 - x`. Plain arithmetic, indexing and conversions carry proof
obligations; these kernels have no proofs, so the module sets
`mp.autoProve false` (with automation on, q68 crashes Lean's kernel with deep
recursion; on every other kernel it only leaves warnings, and the emitted
object is byte-identical either way) and the program is linked with the
documented `mp build ... unproved`. `maxRecDepth 1024` (Lean's default is
512) lets the elaborator type the larger kernels.

The program is a reactor: `init` reads /proc/self/cmdline (the route of
Millipede.Lib.Args, through `openAt` of the repository's C shim
scripts/examples/sys.c) into a buffer of 2^17 bytes, Linux's MAX_ARG_STRLEN,
and exits with status 1 if the command line fills it (Lib.Args holds only 4096
bytes, and the link time grows faster than linearly with the root, so the
2 MiB ARG_MAX is out of reach). Each `step` runs kernel k on the next argument
and writes the answer through Millipede.Lib.Io's buffered `Output`. Millipede
has no integer parsing or printing, so the driver parses digits and writes
decimals by hand.
"""

import ast
from functools import cache

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "Millipede"
KEY = "millipede"
NOTE = "Lean-embedded language linked in its documented unproved mode, so no Millipede safety theorem covers the binary. Loops are bounded for loops with a break."
VERSION = "0.1.0+cec903f"
SOURCE = "https://github.com/graydon/millipede"
REVISION = "cec903fc5eceb6a572533490b9f66956e000d342"
LICENSE = "MIT"
TOOL = "lean/lean-4.35.0-linux/bin/lean"
DIGEST = "bf8d54e4714cc4b03d3f6bb34c83b7202b87e49c8bfcbff6895c085bb90ceb38"
ARTIFACT = "suite"
LAUNCH = ["./suite"]
RUN_ENV = {}

INDENT = "  "
OPS = {
    ast.Add: "+",
    ast.Sub: "-",
    ast.Mult: "*",
    ast.FloorDiv: "/",
    ast.Mod: "%",
    ast.Eq: "==",
    ast.NotEq: "!=",
    ast.Lt: "<",
    ast.LtE: "≤",
    ast.Gt: ">",
    ast.GtE: "≥",
    ast.And: "&&",
    ast.Or: "||",
}
# Lean's precedences: `||` 30, `&&` 35, comparisons 50, `+ -` 65, `* / %` 70.
LEVEL = {
    ast.Or: 30,
    ast.And: 35,
    ast.Eq: 50,
    ast.NotEq: 50,
    ast.Lt: 50,
    ast.LtE: 50,
    ast.Gt: 50,
    ast.GtE: 50,
    ast.Add: 65,
    ast.Sub: 65,
    ast.Mult: 70,
    ast.FloorDiv: 70,
    ast.Mod: 70,
}


def level(node):
    if isinstance(node, ast.UnaryOp):
        return 100 if isinstance(node.operand, ast.Constant) else 65
    if isinstance(node, ast.BoolOp | ast.BinOp):
        return LEVEL[type(node.op)]
    if isinstance(node, ast.Compare):
        return LEVEL[type(node.ops[0])]
    return 100


class Kernel:
    def __init__(self, task):
        self.task = task
        self.lines = []
        self.scopes = [{}]

    def wrap(self, node, least):
        text = self.expr(node)
        return f"({text})" if level(node) < least else text

    def index(self, node):
        if isinstance(node, ast.Name):
            return f"{self.expr(node)}.toUsize"
        return f"({self.expr(node)}).toUsize"

    def expr(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            return "v" + node.id
        if isinstance(node, ast.Call):
            if ast.unparse(node) != "len(s)":
                raise ValueError(ast.dump(node))
            return "vs.len.toInt64"
        if isinstance(node, ast.Subscript):
            if node.value.id == "table":
                return f"vtable[{self.index(node.slice)}]"
            return f"vs[{self.index(node.slice)}].toInt64"
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            if isinstance(node.operand, ast.Constant):
                return f"-{node.operand.value}"
            return f"0 - {self.wrap(node.operand, 66)}"
        if isinstance(node, ast.BinOp):
            mine = LEVEL[type(node.op)]
            left = self.wrap(node.left, mine)
            right = self.wrap(node.right, mine + 1)
            return f"{left} {OPS[type(node.op)]} {right}"
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left = self.wrap(node.left, 51)
            right = self.wrap(node.comparators[0], 51)
            return f"{left} {OPS[type(node.ops[0])]} {right}"
        if isinstance(node, ast.BoolOp):
            mine = LEVEL[type(node.op)]
            return f" {OPS[type(node.op)]} ".join(self.wrap(v, mine + 1) for v in node.values)
        raise ValueError(ast.dump(node))

    def put(self, depth, text):
        self.lines.append([INDENT * depth, text])

    def assign(self, depth, target, value):
        if isinstance(target, ast.Subscript):
            self.put(depth, f"vtable[{self.index(target.slice)}] := {value}")
            return
        name = "v" + target.id
        for scope in reversed(self.scopes):
            if name in scope:
                scope[name][1] = "let mut "
                self.put(depth, f"{name} := {value}")
                return
        line = [INDENT * depth, "let ", f"{name} : Int64 := {value}"]
        self.scopes[-1][name] = line
        self.lines.append(line)

    def nested(self, depth, statements):
        self.scopes.append({})
        self.block(depth + 1, statements)
        self.scopes.pop()

    def branch(self, depth, st, head="if"):
        self.put(depth, f"{head} {self.expr(st.test)} then")
        self.nested(depth, st.body)
        if len(st.orelse) == 1 and isinstance(st.orelse[0], ast.If):
            self.branch(depth, st.orelse[0], "else if")
        elif st.orelse:
            self.put(depth, "else")
            self.nested(depth, st.orelse)

    def block(self, depth, statements):
        for st in statements:
            if isinstance(st, ast.Return):
                self.put(depth, f"return {self.expr(st.value)}")
            elif isinstance(st, ast.Assign) and ast.unparse(st.targets[0]) == "table":
                self.put(depth, "let mut vtable : Arr Int64 257 := .replicate _ 0")
            elif isinstance(st, ast.Assign):
                self.assign(depth, st.targets[0], self.expr(st.value))
            elif isinstance(st, ast.AugAssign):
                mine = LEVEL[type(st.op)]
                value = f"{self.wrap(st.target, mine)} {OPS[type(st.op)]} {self.wrap(st.value, mine + 1)}"
                self.assign(depth, st.target, value)
            elif isinstance(st, ast.While):
                self.put(depth, "for _ in 0...<sizeMax do")
                self.put(depth + 1, f"if !({self.expr(st.test)}) then break")
                self.nested(depth, st.body)
            elif isinstance(st, ast.If):
                self.branch(depth, st)
            else:
                raise ValueError(ast.dump(st))

    def render(self):
        name = "q" + str(list(TASKS).index(self.task))
        param = "vn : Int64" if self.task in NUMERIC else "vs : &[UInt8]"
        self.block(1, body(self.task))
        lines = ["".join(line) for line in self.lines]
        return "\n".join([f"mp def {name} ({param}) : Int64 := do", *lines])


@cache
def kernels():
    return {t: Kernel(t).render() for t in TASKS}


HEAD = """module

public import Millipede.Lib.Io

set_option experimental.vcgen true
set_option mp.autoProve false
set_option maxRecDepth 1024

namespace Suite

open Millipede Millipede.Lib.Sys Millipede.Lib.Io

/-- The bytes of the command line the program reads, Linux's MAX_ARG_STRLEN. -/
public abbrev argMax : Nat := 131072

/- The number the decimal digits of `a` spell. -/
mp def parseInt (a : &[UInt8]) : Int64 := do
  let mut v : Int64 := 0
  for c in a do
    v := v * 10 + (c - 48).toInt64
  return v"""

DRIVER = """/-- The root: the command line, where the next argument starts, the selector and the output. -/
public structure Root where
  args : Arr UInt8 argMax
  len : usize
  pos : usize
  k : UInt64
  out : Output
  outBuf : Arr UInt8 4096
  deriving Data

/- Read the command line into `buf`: the number of bytes read. -/
mp def readArgs (buf : &mut Arr UInt8 argMax) : usize := do
  let path : Arr UInt8 18 := "/proc/self/cmdline"
  let r := openAt (&path[0...<18]) 0 0
  if r < 0 then
    return 0
  let fd := r.toUInt64
  let mut len : usize := 0
  for _ in 0...<argMax do
    if len ≥ argMax then break
    let n := fdRead fd (&mut buf[len...<argMax])
    if n ≤ 0 || n > (argMax - len).toInt64 then break
    len := len + n.toUsize
  let _ := fdClose fd
  return len

/- Where the argument that starts at `start` ends: its zero byte, or `len`. -/
mp def argEnd (buf : &Arr UInt8 argMax) (len : usize) (start : usize) : usize := do
  let mut stop := start
  for _ in 0...<argMax do
    if stop ≥ len then break
    if buf[stop] == 0 then break
    stop := stop + 1
  return stop

/- Write `v` in decimal. -/
mp def putDec (out : &mut Output) (buf : &mut Arr UInt8 4096) (v : Int64) : Unit := do
  let mut u : UInt64 := bitsToUInt64 v
  if v < 0 then
    putByte (&mut out) (&mut buf) '-'
    u := 0 -% u
  let mut digits : Arr UInt8 20 := .replicate _ 0
  let mut n : usize := 0
  for _ in 0...<20 do
    digits[19 - n] := (u % 10).toUInt8 + 48
    n := n + 1
    u := u / 10
    if u == 0 then break
  for i in 0...<20 do
    if i ≥ 20 - n then
      putByte (&mut out) (&mut buf) digits[i]

public mp def suiteInit (r : &mut Root) : Unit := do
  Output.start (&mut r.out) 1
  let len := readArgs (&mut r.args)
  if len ≥ argMax then
    let _ := sysExit 1
  else
    r.len := len
    let start := argEnd (&r.args) len 0 + 1
    let stop := argEnd (&r.args) len start
    r.k := (parseInt (&r.args[start...<stop])).toUInt64
    r.pos := stop + 1

public mp def suiteStep (r : &mut Root) : Unit := do
  if r.pos ≥ r.len then
    let _ := flush (&mut r.out) (&mut r.outBuf)
    let _ := sysExit 0
  else
    let stop := argEnd (&r.args) r.len r.pos
    let v := run r.k (&r.args[r.pos...<stop])
    putDec (&mut r.out) (&mut r.outBuf) v
    putByte (&mut r.out) (&mut r.outBuf) '\\n'
    r.pos := stop + 1

mp program suite units [Millipede.Lib.Sys, Millipede.Lib.Io] (root : Root) init suiteInit
  step suiteStep invariant fun _ => True

end Suite

mp unit"""


def dispatch():
    arms = []
    for i, t in enumerate(TASKS):
        arg = "(parseInt a)" if t in NUMERIC else "a"
        arms.append(f"  | {i} => return q{i} {arg}")
    head = "/- Kernel `k` on the argument `a`. -/\nmp def run (k : UInt64) (a : &[UInt8]) : Int64 := do\n  match k with\n"
    return head + "\n".join(arms) + "\n  | _ => return 0"


def files():
    parts = [HEAD, *kernels().values(), dispatch(), DRIVER]
    return {"Suite.lean": "\n\n".join(parts) + "\n"}


LAKEFILE = """name = "suite"
defaultTargets = ["Suite"]

[leanOptions]
autoImplicit = false
experimental.module = true

[[require]]
name = "millipede"
path = "{repo}"

[[lean_lib]]
name = "Suite"
"""

LINK = 'import Suite\nmp build Suite.suite "suite" c ["sys.o"] unproved\n'


def build(folder, tools):
    """Elaborate the module with Lake and link it with `mp build`; sys.o is the repository's C shim,
    compiled with the flags of scripts/test-examples.sh."""
    repo = tools / "repo"
    (folder / "lakefile.toml").write_text(LAKEFILE.format(repo=repo))
    (folder / "lean-toolchain").write_text((repo / "lean-toolchain").read_text())
    (folder / "Link.lean").write_text(LINK)
    bin_dir = (tools / TOOL).parent
    env = {"PATH": f"{bin_dir}:/usr/bin:/bin"}
    step(["gcc", "-O1", "-ffreestanding", "-fno-stack-protector", "-fno-asynchronous-unwind-tables",
          "-fcf-protection=none", "-c", "-o", "sys.o", repo / "scripts/examples/sys.c"], cwd=folder)
    step([bin_dir / "lake", "build"], cwd=folder, env=env)
    step([bin_dir / "lake", "env", "lean", "Link.lean"], cwd=folder, env=env)
    return [ARTIFACT]
