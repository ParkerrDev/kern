"""Emit the shared programs in Fire's system dialect and build them natively."""

import ast
from copy import deepcopy
from functools import cache
from hashlib import sha256
import os
from pathlib import Path
import subprocess

from .cases import NUMERIC, TASKS
from .emit import body
from .functional import indent, live, writes

VERSION = "0.0.3.2"
COMMIT = "8754f218b77ac4706177c506d9daa462ad2e96ff"
COMPILER = "863b87503d9a0e4104d35eb2c7b7dc454b9aba759e3b6494fa554176fdb204a1"
LINKER = "e96ba22f1ff0ebda21e2778d40a0e89159e9e08846e4bec51ee2080ec78a87d4"
OPS = {
    ast.Add: "+",
    ast.Sub: "-",
    ast.Mult: "*",
    ast.Mod: "%",
    ast.FloorDiv: "/",
    ast.Eq: "=",
    ast.NotEq: "!=",
    ast.Lt: "<",
    ast.Gt: ">",
    ast.LtE: "<=",
    ast.GtE: ">=",
    ast.And: "&&",
    ast.Or: "||",
}
OPPOSITE = {
    ast.Eq: ast.NotEq,
    ast.NotEq: ast.Eq,
    ast.Lt: ast.GtE,
    ast.GtE: ast.Lt,
    ast.Gt: ast.LtE,
    ast.LtE: ast.Gt,
    ast.And: ast.Or,
    ast.Or: ast.And,
}


def negate(test):
    """Put the loop exit first, following the compiler's own loops."""
    test = deepcopy(test)
    if isinstance(test, ast.BoolOp):
        test.op = OPPOSITE[type(test.op)]()
        test.values = [negate(v) for v in test.values]
    elif isinstance(test, ast.Compare):
        test.ops = [OPPOSITE[type(test.ops[0])]()]
    else:
        raise ValueError(ast.dump(test))
    return test


class Length(ast.NodeTransformer):
    """Measure a C string once instead of once per loop test."""

    def visit_Call(self, node):
        if ast.unparse(node) != "len(s)":
            raise ValueError(ast.dump(node))
        return ast.Name("length", ast.Load())


def unsigned(node, known):
    """Prove that a word is nonnegative, conservatively."""
    if isinstance(node, ast.Constant):
        return node.value >= 0
    if isinstance(node, ast.List):
        return True
    if isinstance(node, ast.Name):
        return node.id in known
    if isinstance(node, ast.Subscript):
        return node.value.id == "s" or "table" in known
    if isinstance(node, ast.BinOp) and not isinstance(node.op, ast.Sub):
        return unsigned(node.left, known) and unsigned(node.right, known)
    return False


def nonnegative(nodes, parameters):
    """Find variables whose every assignment is provably nonnegative."""
    pairs = []
    for node in ast.walk(ast.Module(body=nodes, type_ignores=[])):
        if isinstance(node, ast.Assign):
            pairs.append((node.targets[0], node.value))
        elif isinstance(node, ast.AugAssign):
            pairs.append((node.target, ast.BinOp(node.target, node.op, node.value)))
    target = lambda t: t.id if isinstance(t, ast.Name) else "table"
    known = {"length", *parameters, *(target(t) for t, _ in pairs)}
    while True:
        bad = {target(t) for t, value in pairs if not unsigned(value, known)}
        if not bad & known:
            return known
        known -= bad


class Emitter:
    def __init__(self, task):
        self.name = "q" + str(list(TASKS).index(task))
        self.arg = "n" if task in NUMERIC else "s"
        self.nodes = [Length().visit(s) for s in deepcopy(body(task))]
        self.positive = nonnegative(self.nodes, {"n", "s"})
        self.helpers = []
        self.serial = 0

    def fresh(self, base):
        self.serial += 1
        return base + str(self.serial)

    def expr(self, node, env):
        val = lambda n: self.expr(n, env)
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            return env[node.id]
        if isinstance(node, ast.UnaryOp):
            return f"(0 - {val(node.operand)})"
        if isinstance(node, ast.Subscript):
            a, i = val(node.value), val(node.slice)
            if node.value.id == "table":
                return f"rtLoad({a} + {i} * 8)"
            return f"rtByte({a} + {i})"
        if isinstance(node, ast.Compare):
            return self.compare(type(node.ops[0]), node.left, node.comparators[0], val)
        if isinstance(node, ast.BoolOp):
            parts = node.values
        else:
            parts = [node.left, node.right]
        return "(" + f" {OPS[type(node.op)]} ".join(map(val, parts)) + ")"

    def compare(self, op, a, b, val):
        equality = op in (ast.Eq, ast.NotEq)
        if equality or unsigned(a, self.positive) and unsigned(b, self.positive):
            return f"({val(a)} {OPS[op]} {val(b)})"
        # Words are unsigned, so these need the shared signed comparison.
        if op in (ast.Gt, ast.LtE):
            a, b = b, a
        test = f"less({val(a)}, {val(b)})"
        return test if op in (ast.Lt, ast.Gt) else "!" + test

    def bind(self, name, value, rest):
        return f"let {name} := {value};\n{rest}"

    def branch(self, test, yes, no):
        return f"if {test} then\n{indent(yes)}\nelse\n{indent(no)}"

    def function(self, name, args, code):
        if len(args) > 8:
            raise ValueError(f"{name} needs {len(args)} parameters")
        signature = ", ".join(f"v{k}: u64" for k in args)
        return f"partial def {name}({signature}) : u64 :=\n{indent(code)}"

    def loop(self, node, rest, env, end, parent):
        key = self.fresh(self.name + "l")
        later = live(rest, end.live)
        outputs = sorted((writes(node.body) & later) - {"table"})
        early = any(isinstance(v, ast.Return) for v in ast.walk(node))
        # One result returns normally. Otherwise the exit continues the program.
        single = len(outputs) <= 1 and not early
        args = sorted(env.keys() & live([node], outputs if single else later))
        nested = {n: "v" + n for n in args}

        def again(state):
            return key + "(" + ", ".join(state[n] for n in args) + ")"

        again.live = set(args)
        step = self.block(node.body, nested, again, parent)
        if single:
            leave = nested[outputs[0]] if outputs else "0"
        else:
            leave = self.block(rest, nested, end, parent)
        code = self.branch(self.expr(negate(node.test), nested), leave, step)
        self.helpers.append(self.function(key, args, code))
        call = again(env)
        if not single:
            return call
        tmp = self.fresh("r")
        updated = {**env, **({outputs[0]: tmp} if outputs else {})}
        return self.bind(tmp, call, self.block(rest, updated, end, parent))

    def assignment(self, st, env):
        target = st.target if isinstance(st, ast.AugAssign) else st.targets[0]
        value = self.expr(st.value, env)
        if isinstance(st, ast.AugAssign):
            value = f"({self.expr(target, env)} {OPS[type(st.op)]} {value})"
        if isinstance(target, ast.Subscript):
            index = self.expr(target.slice, env)
            return None, f"rtStore({env['table']} + {index} * 8, {value})"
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
            if (
                len(st.body) == 1
                and not st.orelse
                and isinstance(st.body[0], (ast.Assign, ast.AugAssign))
            ):
                key, value = self.assignment(st.body[0], env)
                if key in env:
                    value = f"if {test} then {value} else {env[key]}"
                    return self.assign(key, value, rest, env, end, parent)
            return self.branch(
                test,
                self.block(st.body + rest, env, end, parent),
                self.block(st.orelse + rest, env, end, parent),
            )
        key, value = self.assignment(st, env)
        return self.assign(key, value, rest, env, end, parent)

    def assign(self, key, value, rest, env, end, parent):
        var = self.fresh("x")
        env = {**env, key: var} if key else env
        return self.bind(var, value, self.block(rest, env, end, parent))

    def render(self):
        def missing(_):
            raise ValueError(self.name)

        missing.live = set()
        table = "table" in writes(self.nodes)
        nodes, env = self.nodes, {self.arg: "v" + self.arg}
        sized = "length" in live(nodes, set())
        if sized:
            env["length"] = "vlength"
        if table:
            # The outer function owns the table, so every exit releases it.
            rest = [s for s in nodes if not ast.unparse(s).startswith("table = ")]
            if len(rest) != len(nodes) - 1:
                raise ValueError("expected one unconditional table")
            nodes, env["table"] = rest, "vtable"
        text = self.block(nodes, env, missing, lambda answer: answer)
        if sized:
            text = self.bind("vlength", "sys_strlen(vs)", text)
        if table:
            args = [self.arg, "table"]
            self.helpers.append(self.function(self.name + "t", args, text))
            text = f"""let vtable := table();
let answer := {self.name}t(v{self.arg}, vtable);
let done := sys_free(vtable);
answer"""
        self.helpers.append(self.function(self.name, [self.arg], text))
        return "\n\n".join(self.helpers)


@cache
def kernels():
    return {t: Emitter(t).render() for t in TASKS}


PREFIX = """-- Words are unsigned. Offset both sides to compare them as signed values.
partial def less(a: u64, b: u64) : bool :=
  a + 9223372036854775808 < b + 9223372036854775808

partial def buf(count: u64, size: u64) : u64 :=
  let p := sys_calloc(count, size);
  if p = 0 then sys_exit(2) else p

partial def table() : u64 := buf(257, 8)
"""
DRIVER = """
partial def digits(p: u64, n: u64) : u64 :=
  let end := if n < 10 then p else digits(p, n / 10);
  let c := rtSetByte(end, n % 10 + 48);
  end + 1

partial def line(p: u64, n: u64) : u64 :=
  let minus := if less(n, 0) then rtSetByte(p, 45) else 0;
  let end := if minus = 0 then digits(p, n) else digits(p + 1, 0 - n);
  let c := rtSetByte(end, 10);
  end + 1

CHOOSE
partial def answers(k: u64, argv: u64, i: u64, argc: u64, out: u64) : u64 :=
  if i >= argc then out else
  let n := choose(k, rtLoad(argv + i * 8));
  answers(k, argv, i + 1, argc, line(out, n))

partial def writeAll(p: u64, n: u64) : u64 :=
  if n = 0 then 0 else
  let sent := sys_write(1, p, n);
  if sent = 0 || sent > n then sys_exit(2) else writeAll(p + sent, n - sent)

partial def main(argc: u64, argv: u64) : u64 :=
  if argc < 2 then 2 else
  let out := buf(argc, 21);
  let end := answers(sys_atol(rtLoad(argv + 8)), argv, 2, argc, out);
  writeAll(out, end - out)
"""


def dispatch():
    """Stay within the compiler's 480 temporaries per function."""
    arms = []
    for i, t in enumerate(TASKS):
        a = "sys_atol(a)" if t in NUMERIC else "a"
        arms.append(f"  if k = {i} then q{i}({a}) else")
    half = len(arms) // 2
    text = ""
    for name, part in (("chooseHigh", arms[half:]), ("chooseLow", arms[:half])):
        lines = "\n".join(part)
        text += f"partial def {name}(k: u64, a: u64) : u64 :=\n"
        text += f"{lines}\n  sys_exit(2)\n\n"
    return (
        text
        + f"""partial def choose(k: u64, a: u64) : u64 :=
  if k < {half} then chooseLow(k, a) else chooseHigh(k, a)
"""
    )


def source():
    driver = DRIVER.replace("CHOOSE", dispatch())
    return "\n".join([PREFIX, "\n\n".join(kernels().values()), driver])


def build(folder):
    """Compile with the released native kit, using its own release link step."""
    if not os.environ.get("FIRE_ROOT"):
        raise ValueError("set FIRE_ROOT to the kit described in edition4.md")
    root = Path(os.environ["FIRE_ROOT"]).resolve(strict=True)
    compiler, linker = root / ".fire-build/firec", root / "bootstrap/link.sh"
    for path, digest in ((compiler, COMPILER), (linker, LINKER)):
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"expected {path.name} from Fire {VERSION}")
    code = (folder / "Suite.fire").read_bytes()
    unit = subprocess.run(
        [compiler, "--system"], input=code, stdout=subprocess.PIPE, check=True, timeout=60
    )
    (folder / "suite.o").write_bytes(unit.stdout)
    subprocess.run(
        ["sh", linker, "program", "suite.o", "suite"],
        cwd=folder,
        env={**os.environ, "FIRE_PROFILE": "release"},
        check=True,
        timeout=60,
    )
    return f"Fire {VERSION} (native, system dialect)"


if __name__ == "__main__":
    print(build(Path.cwd()))
