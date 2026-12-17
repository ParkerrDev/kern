"""Lower the index's byte and integer kernels to immutable bindings and tail calls."""

import ast
from functools import cache
from evaluation.matched.cases import NUMERIC, TASKS
from evaluation.matched.emit import body

OPS = {
    ast.Add: "+",
    ast.Sub: "-",
    ast.Mult: "*",
    ast.Mod: "mod",
    ast.FloorDiv: "/",
    ast.Eq: "=",
    ast.NotEq: "!=",
    ast.Lt: "<",
    ast.Gt: ">",
    ast.LtE: "<=",
    ast.GtE: ">=",
    ast.And: "and",
    ast.Or: "or",
}


def names(statements, context):
    return {
        n.id
        for s in statements
        for n in ast.walk(s)
        if isinstance(n, ast.Name) and isinstance(n.ctx, context) and n.id != "len"
    }


def writes(block):
    result = names(block, ast.Store)
    if any(
        isinstance(v, ast.Subscript) and isinstance(v.ctx, ast.Store)
        for s in block
        for v in ast.walk(s)
    ):
        result.add("table")
    return result


def reads(block):
    return names(block, ast.Load) | {
        n.target.id
        for s in block
        for n in ast.walk(s)
        if isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name)
    }


def live(block, later):
    """Compute the live inputs, including loop exits that skip every iteration."""
    needed = set(later)
    for st in reversed(block):
        if isinstance(st, ast.Return):
            needed = reads([st])
        elif isinstance(st, ast.If):
            needed = reads([st.test]) | live(st.body, needed) | live(st.orelse, needed)
        elif isinstance(st, ast.While):
            needed |= reads([st.test])
            while True:
                dependencies = live(st.body, needed)
                if dependencies <= needed:
                    break
                needed |= dependencies
        else:
            needed = (needed - writes([st])) | reads([st])
    return needed


def indent(text):
    return "\n".join("  " + line for line in text.splitlines())


def typ(name):
    return {"s": "[]u8", "table": "Table"}.get(name, "i64")


class Emitter:
    def __init__(self, lang, task):
        self.gig = lang == "Gig"
        self.name = "q" + str(list(TASKS).index(task))
        self.arg = "n" if task in NUMERIC else "s"
        self.helpers = []
        self.serial = 0

    def fresh(self, base):
        self.serial += 1
        return base + str(self.serial)

    def call(self, target, arguments):
        if self.gig:
            return target + "(" + ", ".join(arguments) + ")"
        return "(" + target + " " + " ".join(arguments) + ")"

    def expr(self, node, env):
        val = lambda n: self.expr(n, env)
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            return env[node.id]
        if isinstance(node, ast.UnaryOp):
            return (
                "(-" + val(node.operand) + ")"
                if self.gig
                else "(- 0 " + val(node.operand) + ")"
            )
        if isinstance(node, ast.Call):
            s = val(node.args[0])
            return f"@as(i64, @intCast({s}.len))" if self.gig else f"(len {s})"
        if isinstance(node, ast.Subscript):
            a, i = val(node.value), val(node.slice)
            if not self.gig:
                return f"(at {a} {i})"
            if node.value.id == "table":
                return f"get({a}, {i})"
            return f"@as(i64, {a}[@intCast({i})])"
        if isinstance(node, ast.Compare):
            op, parts = node.ops[0], [node.left, *node.comparators]
        elif isinstance(node, ast.BoolOp):
            op, parts = node.op, node.values
        else:
            op, parts = node.op, [node.left, node.right]
        return self.binary(OPS[type(op)], list(map(val, parts)))

    def binary(self, op, args):
        if self.gig:
            if op in ("/", "mod"):
                return self.call("@divFloor" if op == "/" else "@mod", args)
            return "(" + (" " + ("==" if op == "=" else op) + " ").join(args) + ")"
        if op == "!=":
            return f"(not {self.call('=', args)})"
        return self.call(op, args)

    def bind(self, name, value, rest, kind="i64"):
        if self.gig:
            annotation = ": " + kind if kind else ""
            return f"const {name}{annotation} = {value};\n{rest}"
        return f"(let (({name} {value}))\n{indent(rest)})"

    def branch(self, test, yes, no):
        if self.gig:
            return f"if ({test}) {{\n{indent(yes)}\n}} else {{\n{indent(no)}\n}}"
        return f"(if {test}\n{indent(yes)}\n{indent(no)})"

    def function(self, name, args, result, code):
        if self.gig:
            signature = ", ".join(f"v{k}: {typ(k)}" for k in args)
            return f"fn {name}({signature}) {result} {{\n{indent(code)}\n}}"
        signature = " ".join("v" + k for k in args)
        return f"(def {name} ({signature})\n{indent(code)})"

    def loop(self, node, rest, env, end, parent):
        # Only values needed by the continuation cross the loop boundary.
        key = self.fresh(self.name + "l")
        outputs = sorted(writes(node.body) & live(rest, end.live))
        args = sorted(env.keys() & live([node], outputs))
        if self.gig and "table" in outputs:
            outputs.remove("table")
        early = any(isinstance(v, ast.Return) for v in ast.walk(node))
        single = len(outputs) == 1 and not early
        nested = {n: "v" + n for n in args}
        result = key + "R"
        if self.gig and not single:
            fields = [f"v{n}: {typ(n)}" for n in outputs]
            if early:
                fields.append("early: ?i64 = null")
            self.helpers.append(
                f"const {result} = struct {{ " + ", ".join(fields) + " };"
            )

        def exit_loop(state, answer=None):
            values = [state.get(n, "0") if answer is None else "0" for n in outputs]
            if single:
                return self.finish(values[0])
            if self.gig:
                pairs = [f".v{n} = {v}" for n, v in zip(outputs, values, strict=True)]
                if answer is not None:
                    pairs.append(".early = " + answer)
                return "return .{ " + ", ".join(pairs) + " };"
            return self.call("vec", [answer or "nil", *values])

        def again(state):
            call = self.call(key, [state[n] for n in args])
            return "tail return " + call + ";" if self.gig else call

        again.live = set(args)
        step = self.block(node.body, nested, again, lambda value: exit_loop({}, value))
        code = self.branch(self.expr(node.test, nested), step, exit_loop(nested))
        self.helpers.append(self.function(key, args, "i64" if single else result, code))
        tmp = self.fresh("r")
        updated = env.copy()
        for i, n in enumerate(outputs, 1):
            updated[n] = (
                tmp if single else (f"{tmp}.v{n}" if self.gig else f"(at {tmp} {i})")
            )
        later = self.block(rest, updated, end, parent)
        if early:
            if self.gig:
                later = f"if ({tmp}.early) |answer| {{ {parent('answer')} }}\n{later}"
            else:
                answer = f"(at {tmp} 0)"
                later = self.branch(f"(null {answer})", later, parent(answer))
        invocation = self.call(key, [env[n] for n in args])
        if self.gig and not outputs and not early:
            return f"_ = {invocation};\n{later}"
        return self.bind(tmp, invocation, later, "")

    def finish(self, answer):
        return "return " + answer + ";" if self.gig else answer

    def assignment(self, st, env):
        target = st.target if isinstance(st, ast.AugAssign) else st.targets[0]
        if isinstance(target, ast.Name) and target.id == "table":
            return "table", "(i64-vec-make 257 0)"
        value = self.expr(st.value, env)
        if isinstance(st, ast.AugAssign):
            value = self.binary(OPS[type(st.op)], [self.expr(target, env), value])
        if isinstance(target, ast.Subscript):
            index = self.expr(target.slice, env)
            return "table", self.call("put", [env["table"], index, value])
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
                if key in env and key != "table":
                    old = env[key]
                    value = (
                        f"if ({test}) {value} else {old}"
                        if self.gig
                        else f"(if {test} {value} {old})"
                    )
                    return self.assign(key, value, rest, env, end, parent)
            return self.branch(
                test,
                self.block(st.body + rest, env, end, parent),
                self.block(st.orelse + rest, env, end, parent),
            )
        key, value = self.assignment(st, env)
        return self.assign(key, value, rest, env, end, parent)

    def assign(self, key, value, rest, env, end, parent):
        if self.gig and key == "table":
            action = "" if value.startswith("(") else value + ";\n"
            return action + self.block(rest, {**env, "table": "vtable"}, end, parent)
        var = self.fresh("x")
        return self.bind(var, value, self.block(rest, {**env, key: var}, end, parent))

    def render(self, task):
        def missing(_):
            raise ValueError(task)

        missing.live = set()
        nodes = body(task)
        text = self.block(nodes, {self.arg: "v" + self.arg}, missing, self.finish)
        params = [self.arg]
        if self.gig and "table" in writes(nodes):
            params.append("table")
            self.helpers.append(self.function(self.name + "buf", params, "i64", text))
            params = [self.arg]
            text = f"""const buf = std.heap.page_allocator.alloc(i64, 257, 0) catch @panic("allocation failed");
const answer = unsafe ptr: {{ break :ptr {self.name}buf(v{self.arg}, .{{ .ptr = buf.ptr }}); }};
std.heap.page_allocator.free(i64, move buf);
return answer;"""
        return "\n".join([*self.helpers, self.function(self.name, params, "i64", text)])


@cache
def kernels(lang):
    if lang not in ("Alien", "Gig"):
        raise ValueError(lang)
    return {t: Emitter(lang, t).render(t) for t in TASKS}


GIG_PREFIX = """const std = @import("std");

const Table = struct { ptr: [*]raw i64 };
fn get(table: Table, i: i64) i64 {
    if (i < 0 or i >= 257) @panic("invalid index");
    return unsafe blk: { break :blk table.ptr[@intCast(i)]; };
}
fn put(table: Table, i: i64, value: i64) void {
    if (i < 0 or i >= 257) @panic("invalid index");
    unsafe { table.ptr[@intCast(i)] = value; }
}
"""
GIG_DRIVER = """
fn go(task: usize, i: usize, w: std.Io.Writer) void {
    const a = std.process.args().get(i) orelse return;
    const result: i64 = switch (task) {
CASES
        else => return,
    };
    w.print("{d}\\n", .{result}) catch return;
    tail return go(task, i + 1, w);
}

pub fn main() void {
    const task = std.fmt.parseInt(usize, std.process.args().get(1) orelse return, 10) catch return;
    const out = std.Io.Writer.Buffered(4096).init(std.Io.Writer.stdout());
    const w = out.writer();
    go(task, 2, w);
    w.flush() catch return;
}
"""
ALIEN_DRIVER = """
(def choose (k a)
  (cond
CASES
    (t -1)))

(def emit-inputs (k xs) !io
  (if (null xs) 0
    (progn
      (print (choose k (car xs)))
      (emit-inputs k (cdr xs)))))

(def xa-cli-main () -> i64 !io
  (let ((xs (cdr (sys-argv))))
    (emit-inputs (int (car xs)) (cdr xs))))
"""


def source(lang):
    parts = kernels(lang)
    arms = []
    for i, t in enumerate(TASKS):
        if lang == "Gig":
            a = "std.fmt.parseInt(i64, a, 10) catch return" if t in NUMERIC else "a"
            call = f"q{i}({a})"
            arms.append(f"        {i} => {call},")
        else:
            a = "(int a)" if t in NUMERIC else "a"
            arms.append(f"    ((= k {i}) (q{i} {a}))")
    prefix, driver = (GIG_PREFIX, GIG_DRIVER) if lang == "Gig" else ("", ALIEN_DRIVER)
    return (
        prefix
        + "\n\n".join(parts.values())
        + "\n"
        + driver.replace("CASES", "\n".join(arms))
    )
