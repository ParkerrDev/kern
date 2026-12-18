"""Emit the shared programs as Koru tors and build them natively."""

import ast
from functools import cache
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from .cases import NUMERIC, TASKS
from .emit import body
from .functional import live, writes

VERSION = "0.1.7"
COMMIT = "b5e68b409a6dcc8c7e585d49924b15fe7ab206b3"
ZIG = "0.15.2"
# Zig 0.15.2 cannot link this host's crt1.o, so the build names a glibc and keeps native CPU features.
TARGET = "x86_64-linux-gnu.2.39"
OPS = {
    ast.Add: "+",
    ast.Sub: "-",
    ast.Mult: "*",
    ast.Eq: "==",
    ast.NotEq: "!=",
    ast.Lt: "<",
    ast.Gt: ">",
    ast.LtE: "<=",
    ast.GtE: ">=",
    ast.And: "and",
    ast.Or: "or",
}
DIVIDE = {ast.FloorDiv: "@divTrunc", ast.Mod: "@rem"}
SIMPLE = re.compile(r"-?\d+|[a-z][a-z0-9]*(\.[a-z][a-z0-9]*)?")


def indent(text):
    return "\n".join("    " + line for line in text.splitlines())


def bare(text):
    """Drop parentheses that enclose a whole argument."""
    if not text.startswith("("):
        return text
    depth = 0
    for i, c in enumerate(text):
        depth += (c == "(") - (c == ")")
        if depth == 0:
            return text[1:-1] if i == len(text) - 1 else text
    raise ValueError(text)


def byte(node):
    return isinstance(node, ast.Subscript) and node.value.id == "s"


def small(node):
    return isinstance(node, ast.Constant) and 0 <= node.value <= 255


def uses(statements, name):
    return sum(
        isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, ast.Load)
        for s in statements
        for n in ast.walk(s)
    ) + sum(
        isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name) and n.target.id == name
        for s in statements
        for n in ast.walk(s)
    )


def call(name, args, state):
    """Pass each argument by name, punning unchanged values."""
    parts = [f"v{n}" if state[n] == f"v{n}" else f"v{n}: {bare(state[n])}" for n in args]
    return f"{name}({', '.join(parts)})"


def record(name):
    """Record fields keep the shared prefix. The exit flag and answer are the emitter's own."""
    return name if name in ("e0", "r0") else "v" + name


def fields_of(name, value):
    field = record(name)
    return field if value == field else f"{field}: {bare(value)}"


class Emitter:
    def __init__(self, task):
        self.name = "q" + str(list(TASKS).index(task))
        self.arg = "n" if task in NUMERIC else "s"
        self.nodes = body(task)
        self.helpers = []
        self.serial = 0

    def fresh(self, base):
        self.serial += 1
        return base + str(self.serial)

    def load(self, node, val, wide=True):
        index = bare(val(node.slice))
        if node.value.id == "table":
            return f"vtable[{index}].v"
        item = f"vs[@intCast({index})]"
        return f"@as(i64, {item})" if wide else item

    def binop(self, op, left, right):
        if op in DIVIDE:
            return f"{DIVIDE[op]}({bare(left)}, {bare(right)})"
        return f"({left} {OPS[op]} {right})"

    def expr(self, node, env):
        val = lambda n: self.expr(n, env)
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            return env[node.id]
        if isinstance(node, ast.UnaryOp):
            inner = val(node.operand)
            return "-" + (f"({inner})" if inner.startswith("-") else inner)
        if isinstance(node, ast.Call):
            return "@as(i64, @intCast(vs.len))"
        if isinstance(node, ast.Subscript):
            return self.load(node, val)
        if isinstance(node, ast.Compare):
            a, b = node.left, node.comparators[0]
            # Bytes compare with bytes and small numbers without widening.
            narrow = (byte(a) or byte(b)) and all(byte(n) or small(n) for n in (a, b))
            side = lambda n: self.load(n, val, False) if narrow and byte(n) else val(n)
            return f"({side(a)} {OPS[type(node.ops[0])]} {side(b)})"
        if isinstance(node, ast.BoolOp):
            return "(" + f" {OPS[type(node.op)]} ".join(map(val, node.values)) + ")"
        return self.binop(type(node.op), val(node.left), val(node.right))

    def settle(self, value, finish):
        """Read the table in call position before producing a value."""
        if "vtable[" not in value:
            return finish(value)
        var = self.fresh("t")
        return f"|> val(v: {bare(value)}): {var} " + finish(var)

    def branch(self, test, yes, no):
        return f"|> if({bare(test)})\n" + indent(f"| then {yes}\n| else {no}")

    def loop(self, node, rest, env, end, parent):
        # Only values needed by the continuation cross the loop boundary.
        key = self.fresh(self.name + "l")
        outputs = sorted((writes(node.body) & live(rest, end.live)) - {"table"})
        args = sorted((env.keys() & live([node], outputs)) - {"table"})
        early = any(isinstance(v, ast.Return) for v in ast.walk(node))
        single = len(outputs) == 1 and not early
        void = not outputs and not early
        nested = {n: "v" + n for n in args}
        fields = outputs + (["e0", "r0"] if early else [])

        def exit_loop(state, answer=None):
            if single:
                return self.settle(state.get(outputs[0], "0"), lambda v: "-> " + bare(v))
            values = {n: "0" if answer is not None else state.get(n, "0") for n in outputs}

            def finish(v):
                if early:
                    values.update(e0="0" if answer is None else "1", r0=v)
                return "-> { " + ", ".join(fields_of(n, x) for n, x in values.items()) + " }"

            return self.settle(answer or "0", finish)

        def again(state):
            step = "|> " + call(key, args, state)
            return step if void else step + ": z -> z"

        again.live = set(args)
        step = self.block(node.body, nested, again, lambda value: exit_loop({}, value))
        arms = f"| then {step}" + ("" if void else f"\n| else {exit_loop(nested)}")
        kinds = ", ".join(f"v{n}: {'string' if n == 's' else 'i64'}" for n in args)
        result = "" if void else " -> i64" if single else " -> { " + ", ".join(record(f) + ": i64" for f in fields) + " }"
        test = self.expr(node.test, nested)
        self.helpers.append(f"pub tor {key} {{ {kinds} }}{result}\n{key} = if({bare(test)})\n{indent(arms)}")
        invocation = "|> " + call(key, args, env)
        if void:
            return invocation + " " + self.block(rest, env, end, parent)
        tmp = self.fresh("t")
        updated = {**env, **{n: tmp if single else f"{tmp}.v{n}" for n in outputs}}
        later = self.block(rest, updated, end, parent)
        if early:
            later = self.branch(f"{tmp}.e0 == 1", parent(f"{tmp}.r0"), later)
        return f"{invocation}: {tmp} {later}"

    def assignment(self, st, env):
        target = st.target if isinstance(st, ast.AugAssign) else st.targets[0]
        if isinstance(target, ast.Name) and target.id == "table":
            return "table", None
        value = self.expr(st.value, env)
        if isinstance(st, ast.AugAssign):
            value = self.binop(type(st.op), self.expr(target, env), value)
        if isinstance(target, ast.Subscript):
            return "table", f"vtable[{bare(self.expr(target.slice, env))}].v: {bare(value)}"
        return target.id, value

    def block(self, statements, env, end, parent):
        if not statements:
            return end(env)
        st, *rest = statements
        if isinstance(st, ast.Return):
            return parent(self.expr(st.value, env))
        if isinstance(st, ast.While):
            return self.loop(st, rest, env, end, parent)
        if isinstance(st, ast.If):
            test = self.expr(st.test, env)
            # koruc 0.1.7 nests labels when an equality test sits inside an if expression.
            equality = any(
                isinstance(n, ast.Compare) and isinstance(n.ops[0], (ast.Eq, ast.NotEq))
                for n in ast.walk(st.test)
            )
            if (
                len(st.body) == 1
                and not st.orelse
                and not equality
                and isinstance(st.body[0], (ast.Assign, ast.AugAssign))
            ):
                key, value = self.assignment(st.body[0], env)
                if key in env and key != "table":
                    value = f"(if ({bare(test)}) {bare(value)} else {env[key]})"
                    return self.assign(key, value, rest, env, end, parent)
            return self.branch(
                test,
                self.block(st.body + rest, env, end, parent),
                self.block(st.orelse + rest, env, end, parent),
            )
        key, value = self.assignment(st, env)
        return self.assign(key, value, rest, env, end, parent)

    def assign(self, key, value, rest, env, end, parent):
        if key == "table":
            step = "clear(i: 0)" if value is None else f"std/grid:stored {{ {value} }}"
            return f"|> {step} " + self.block(rest, env, end, parent)
        # Inline a value read once, as Koru's own kernels do, and bind the rest.
        count = uses(rest, key) + (key in end.live)
        if SIMPLE.fullmatch(value) or ("vtable[" not in value and count <= 1):
            return self.block(rest, {**env, key: value}, end, parent)
        var = self.fresh("t")
        return f"|> val(v: {bare(value)}): {var} " + self.block(rest, {**env, key: var}, end, parent)

    def render(self):
        def missing(_):
            raise ValueError(self.name)

        missing.live = set()
        finish = lambda value: self.settle(value, lambda v: "-> " + bare(v))
        tail = self.block(self.nodes, {self.arg: "v" + self.arg}, missing, finish)
        kind = "string" if self.arg == "s" else "i64"
        head = f"pub tor {self.name} {{ v{self.arg}: {kind} }} -> i64\n"
        text = f"{self.name} = {tail[3:]}" if tail.startswith("|> ") else f"{self.name} {tail}"
        return "\n\n".join([*self.helpers, head + text])


@cache
def kernels():
    return {t: Emitter(t).render() for t in TASKS}


PREFIX = """import std/io
import std/grid

std/grid:new(vtable, size: 257) { v: 0[i64] }

pub tor val { v: i64 } -> i64
val -> v

pub tor clear { i: i64 }
clear = if(i < 257)
    | then |> std/grid:stored { vtable[i].v: 0 } |> clear(i: i + 1)
"""
DRIVER = """
pub tor digits { s: string, i: i64, g: i64, v: i64 } -> i64
digits = if(i < @as(i64, @intCast(s.len)))
    | then |> if(s[@intCast(i)] == '-')
        | then |> digits(s, i: i + 1, g: -1, v): z -> z
        | else |> digits(s, i: i + 1, g, v: v * 10 + @as(i64, s[@intCast(i)]) - 48): z -> z
    | else -> g * v

pub tor pick { k: i64, s: string } -> i64
pick = cond(k)
CASES
    | c _ -> -1

pub tor argc {} -> usize
pub tor arg { i: usize } -> string

argc(): c |> if(c > 1)
    | then |> arg(i: 1): a |> digits(s: a, i: 0, g: 1, v: 0): k |> for(2..c)
        ! each i |> arg(i): b |> pick(k, s: b): r |> std/io:print.ln("{{ r:d }}")
"""
# std/args stops at 64 arguments, so this facet reads the process arguments directly.
FACET = """const std = @import("std");

~proc argc|zig { return std.os.argv.len; }

~proc arg|zig { return std.mem.span(std.os.argv[i]); }
"""


def source():
    arms = []
    for i, t in enumerate(TASKS):
        if t in NUMERIC:
            arms.append(f"    | c x when x == {i} |> digits(s, i: 0, g: 1, v: 0): vn |> q{i}(vn): z -> z")
        else:
            arms.append(f"    | c x when x == {i} |> q{i}(vs: s): z -> z")
    return PREFIX + "\n" + "\n\n".join(kernels().values()) + "\n" + DRIVER.replace("CASES", "\n".join(arms))


def build(folder):
    """Compile Suite.k and its Zig facet with a pinned koruc and Zig."""
    root = Path(os.environ["KORU_ROOT"])
    head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    if head != COMMIT:
        raise ValueError(f"expected Koru {COMMIT}, found {head}")
    # KORU_ZIG names Zig 0.15.2 without changing the zig on PATH for the Zig entry.
    zig = os.environ.get("KORU_ZIG") or "zig"
    if subprocess.check_output([zig, "version"], text=True).strip() != ZIG:
        raise ValueError(f"set KORU_ZIG to Zig {ZIG}")
    koruc = root / "zig-out" / "bin" / "koruc"
    if subprocess.check_output([koruc, "--version"], text=True).strip() != "koruc " + VERSION:
        raise ValueError(f"expected koruc {VERSION}")
    env = {
        **os.environ,
        "KORU_ZIG": zig,
        "KORU_BACKEND_TARGET": TARGET,
        "KORU_BACKEND_CPU": "native",
    }
    with tempfile.TemporaryDirectory(dir=folder) as work:
        for name in ("Suite.k", "Suite.kz"):
            shutil.copyfile(Path(folder) / name, Path(work) / name)
        subprocess.run(
            [koruc, "build", "-O", "ReleaseFast", "Suite.k"],
            cwd=work, env=env, check=True, timeout=900, stdout=subprocess.DEVNULL,
        )
        shutil.copyfile(Path(work) / "a.out", Path(folder) / "suite")
    (Path(folder) / "suite").chmod(0o755)
    return f"Koru {VERSION} ({COMMIT[:9]}, Zig {ZIG}, ReleaseFast)"


if __name__ == "__main__":
    print(build(Path.cwd()))
