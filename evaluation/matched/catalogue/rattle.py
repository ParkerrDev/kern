"""Rattle: the shared trees as one crate in Rattle's Rust dialect, proved and built at O3 by Bazel.

Rattle asks for a proof at every operator of plain Rattle and checks nothing at run time. The
documented route for code without contracts is its Rust dialect (a `.rs` root), where overflow,
division by zero and a bad index abort, and the build proves the crate safe with no written proof.
So the kernels are Rust over `i64`, statement for statement: `let` with a type at each first
assignment (`let mut` when it is stored again), compound assignment, `[i64; 257]` for the table, and
the final `return` as the tail expression. A string is `&[u8]`, whose `len()` is O(1) and stays
inline; a byte is widened with `as i64` and an index narrowed with `as usize`. Lines are as
`rattle_format` lays them out. The suite is a `rattle_binary` with `o3 = True` in a Bazel module
that uses the bootstrapped compiler and a Bazel output root kept in the tools folder.
"""

import ast
from functools import cache
import os

from ..cases import NUMERIC, TASKS
from ..emit import body
from . import step

NAME = "Rattle"
KEY = "rattle"
NOTE = "Rust dialect, proved safe and built at O3 by Rattle's own verified backend. Overflow and bad indices abort."
VERSION = "3237c149"
SOURCE = "https://github.com/anthropics/rattle"
REVISION = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
LICENSE = "Apache-2.0"
TOOL = "rattle/build/rattle"
DIGEST = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"
ARTIFACT = "suite"
LAUNCH = ["./suite"]
RUN_ENV = {}

INDENT = "    "
OPS = {
    ast.Add: "+",
    ast.Sub: "-",
    ast.Mult: "*",
    ast.FloorDiv: "/",
    ast.Mod: "%",
    ast.Eq: "==",
    ast.NotEq: "!=",
    ast.Lt: "<",
    ast.LtE: "<=",
    ast.Gt: ">",
    ast.GtE: ">=",
    ast.And: "&&",
    ast.Or: "||",
}
# Rust's binding strength; comparisons don't chain.
LEVEL = {
    ast.Or: 1,
    ast.And: 2,
    ast.Eq: 3,
    ast.NotEq: 3,
    ast.Lt: 3,
    ast.LtE: 3,
    ast.Gt: 3,
    ast.GtE: 3,
    ast.Add: 4,
    ast.Sub: 4,
    ast.Mult: 5,
    ast.FloorDiv: 5,
    ast.Mod: 5,
}
CAST, UNARY, ATOM = 6, 7, 8


def level(node):
    if isinstance(node, ast.BoolOp | ast.BinOp):
        return LEVEL[type(node.op)]
    if isinstance(node, ast.Compare):
        return LEVEL[type(node.ops[0])]
    if isinstance(node, ast.UnaryOp):
        return UNARY
    if isinstance(node, ast.Call) or isinstance(node, ast.Subscript) and node.value.id == "s":
        return CAST
    return ATOM


class Kernel:
    def __init__(self, task):
        self.nodes = body(task)
        self.numeric = task in NUMERIC
        stores = [
            n.id
            for n in ast.walk(ast.Module(self.nodes, []))
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
        ]
        self.mutable = {n for n in stores if stores.count(n) > 1}
        self.declared = set()
        self.lines = []

    def operand(self, node, parent, tight):
        """Parenthesize only where Rust's precedence would regroup the tree."""
        text = self.expr(node)
        weaker = level(node) < parent or tight and level(node) == parent
        return f"({text})" if weaker else text

    def index(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value)
        return self.operand(node, CAST, False) + " as usize"

    def expr(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            return "v" + node.id
        if isinstance(node, ast.Call) and ast.unparse(node) == "len(s)":
            return "vs.len() as i64"
        if isinstance(node, ast.Subscript):
            at = self.index(node.slice)
            if node.value.id == "s":
                return f"vs[{at}] as i64"
            return f"vtable[{at}]"
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return "-" + self.operand(node.operand, UNARY, False)
        if isinstance(node, ast.BoolOp):
            op = f" {OPS[type(node.op)]} "
            return op.join(self.operand(v, level(node), True) for v in node.values)
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left, op, right = node.left, node.ops[0], node.comparators[0]
        elif isinstance(node, ast.BinOp):
            left, op, right = node.left, node.op, node.right
        else:
            raise ValueError(ast.dump(node))
        compare = isinstance(node, ast.Compare)
        mine = level(node)
        first = self.operand(left, mine, compare)
        # `x as i64 < y` would read `i64<` as the start of generic arguments.
        if isinstance(op, ast.Lt | ast.LtE) and first.endswith(" as i64"):
            first = f"({first})"
        return f"{first} {OPS[type(op)]} {self.operand(right, mine, True)}"

    def put(self, depth, line):
        self.lines.append(INDENT * depth + line)

    def assign(self, depth, target, value):
        name = self.expr(target)
        if isinstance(target, ast.Subscript) or target.id in self.declared:
            return self.put(depth, f"{name} = {value};")
        self.declared.add(target.id)
        keyword = "let mut" if target.id in self.mutable else "let"
        self.put(depth, f"{keyword} {name}: i64 = {value};")

    def tail(self, depth, rest):
        while len(rest) == 1 and isinstance(rest[0], ast.If):
            self.put(depth, f"}} else if {self.expr(rest[0].test)} {{")
            self.block(depth + 1, rest[0].body)
            rest = rest[0].orelse
        if rest:
            self.put(depth, "} else {")
            self.block(depth + 1, rest)
        self.put(depth, "}")

    def block(self, depth, nodes):
        for node in nodes:
            if isinstance(node, ast.Return):
                self.put(depth, f"return {self.expr(node.value)};")
            elif isinstance(node, ast.While):
                self.put(depth, f"while {self.expr(node.test)} {{")
                self.block(depth + 1, node.body)
                self.put(depth, "}")
            elif isinstance(node, ast.If):
                self.put(depth, f"if {self.expr(node.test)} {{")
                self.block(depth + 1, node.body)
                self.tail(depth, node.orelse)
            elif isinstance(node, ast.AugAssign):
                op = OPS[type(node.op)]
                self.put(depth, f"{self.expr(node.target)} {op}= {self.expr(node.value)};")
            elif ast.unparse(node) == "table = [0] * 257":
                self.put(depth, "let mut vtable: [i64; 257] = [0; 257];")
            elif isinstance(node, ast.Assign) and len(node.targets) == 1:
                self.assign(depth, node.targets[0], self.expr(node.value))
            else:
                raise ValueError(ast.dump(node))

    def render(self, index):
        arg = "vn: i64" if self.numeric else "vs: &[u8]"
        self.put(0, f"fn q{index}({arg}) -> i64 {{")
        *nodes, last = self.nodes
        if not isinstance(last, ast.Return):
            raise ValueError(ast.dump(last))
        self.block(1, nodes)
        self.put(1, self.expr(last.value))
        self.put(0, "}")
        return "\n".join(self.lines)


@cache
def kernels():
    return {task: Kernel(task).render(i) for i, task in enumerate(TASKS)}


def driver():
    arms = []
    for i, task in enumerate(TASKS):
        arg = "a.parse().unwrap()" if task in NUMERIC else "a.as_bytes()"
        arms.append(f"        {i} => q{i}({arg}),")
    lines = "\n".join(arms)
    return f"""fn run(k: i64, a: &str) -> i64 {{
    match k {{
{lines}
        _ => 0,
    }}
}}

fn main() {{
    let args: Vec<String> = std::env::args().collect();
    let k: i64 = args[1].parse().unwrap();
    for a in &args[2..] {{
        println!("{{}}", run(k, a));
    }}
}}
"""


BUILD = """load("@rattle//bazel:rules.bzl", "rattle_binary")

rattle_binary(
    name = "suite",
    srcs = ["suite.rs"],
    o3 = True,
    root = "suite.rs",
    deps = ["@rattle//library/std"],
)
"""

MODULE = """bazel_dep(name = "rattle")
local_path_override(
    module_name = "rattle",
    path = "{rattle}",
)
"""


def files():
    return {"suite.rs": "\n\n".join([*kernels().values(), driver()]), "BUILD.bazel": BUILD}


def toolchain(text):
    """Rattle's Rust toolchain for AnTT. rules_rust reads it from the root module only, so it is copied."""
    dep = next(line for line in text.splitlines() if line.startswith('bazel_dep(name = "rules_rust"'))
    use = 'use_repo(rust, "rust_toolchains")'
    block = text[text.index("rust = use_extension(") : text.index(use)]
    return f'{dep}\n{block}{use}\nregister_toolchains("@rust_toolchains//:all")\n'


def build(folder, tools):
    """The documented release build: `bazel build` of a proved `rattle_binary` with `o3 = True`."""
    rattle = tools / "rattle"
    module = MODULE.format(rattle=rattle) + toolchain((rattle / "MODULE.bazel").read_text())
    (folder / "MODULE.bazel").write_text(module)
    (folder / ".bazelversion").write_text((rattle / ".bazelversion").read_text())
    flags = [line for line in (rattle / ".bazelrc").read_text().splitlines() if line.startswith("build ")]
    (folder / ".bazelrc").write_text("\n".join(flags) + "\n")
    env = {"BAZELISK_HOME": str(tools / "bazelisk"), "PATH": f"{tools / 'bin'}:{os.environ['PATH']}"}
    bazel = [tools / "bin/bazel", f"--output_user_root={tools / 'bazel-root'}"]
    # Archives already on disk are used before the network; each is still checked against its hash.
    cache = [f"--distdir={tools / 'distdir'}"] if (tools / "distdir").is_dir() else []
    # The first build also checks Rattle's logic and standard library.
    step([*bazel, "build", *cache, ":suite"], cwd=folder, env=env, timeout=7200)
    out = step([*bazel, "cquery", *cache, "--output=files", ":suite"], cwd=folder, env=env).split()
    (folder / ARTIFACT).write_bytes((folder / out[-1]).read_bytes())
    (folder / ARTIFACT).chmod(0o755)
    return [ARTIFACT]
