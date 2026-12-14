"""Typed expression graphs, generated Kern semantics and column reuse."""

import re
import struct
import subprocess
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from itertools import product
from pathlib import Path

if __package__:
    from . import data as kn
else:
    import data as kn

ROOT = Path(__file__).resolve().parent
LIMIT = 1000000
WIDE = 4 * LIMIT**2
BIAS = WIDE * 2
MAX_NODES = 24
require = kn.require


@dataclass(frozen=True)
class Op:
    args: str
    form: str
    bounds: object
    result: str = "i"
    symmetric: bool = False


def plus(x, y):
    return (x[0] + y[0], x[1] + y[1])


def minus(x, y):
    return (x[0] - y[1], x[1] - y[0])


def times(x, y):
    ends = [a * b for a, b in product(x, y)]
    return min(ends), max(ends)


def magnitude(x):
    return (0 if x[0] <= 0 <= x[1] else min(map(abs, x)), max(map(abs, x)))


def saturate(x):
    return tuple(max(-LIMIT, min(LIMIT, i)) for i in x)


# The same forms generate the typed syntax, runtime dispatch and proof obligations.
OPS = {
    "add": Op("ii", "({0}+{1})", plus, symmetric=True),
    "sub": Op("ii", "({0}-{1})", minus),
    "mul": Op("ii", "({0}*{1})", times, symmetric=True),
    "min": Op("ii", "min({0},{1})", lambda x, y: tuple(map(min, x, y)), symmetric=True),
    "max": Op("ii", "max({0},{1})", lambda x, y: tuple(map(max, x, y)), symmetric=True),
    "abs": Op("i", "max({0},-({0}))", magnitude),
    "neg": Op("i", "-({0})", lambda x: (-x[1], -x[0])),
    "sat": Op("i", "clamp({0},-1000000,1000000)", saturate),
    "gt": Op("ii", "({0}>{1})", lambda x, y: (0, 1), "b"),
    "eq": Op("ii", "({0}=={1})", lambda x, y: (0, 1), "b", True),
    "choose": Op(
        "bii", "if {0} {{ {1} }} else {{ {2} }}", lambda _, x, y: (min(x[0], y[0]), max(x[1], y[1]))
    ),
}
CODES = tuple(OPS)


def rules():
    lines = [
        (
            "fn step(op,x,y,z) = if -4000000000000<=x<=4000000000000 && "
            "-4000000000000<=y<=4000000000000 && -4000000000000<=z<=4000000000000 {"
        )
    ]
    laws = []
    for i, (name, info) in enumerate(OPS.items()):
        expr = info.form.format(*[a if k == "i" else f"({a}!=0)" for a, k in zip("xyz", info.args)])
        if info.result == "b":
            expr = f"int({expr})"
        guard = ""
        if name == "mul":
            # A product fitting WIDE must have a factor of magnitude <= sqrt(WIDE).
            # The other factor is at most WIDE, so even the guard box fits i64.
            guard = " && (-2000000<=x<=2000000 || -2000000<=y<=2000000)"
            laws.append(
                f"law exactProduct(x,y) req -{WIDE}<=x<={WIDE} && -{WIDE}<=y<={WIDE} "
                f"&& -{WIDE}<=x*y<={WIDE} = step({i},x,y,0)==x*y"
            )
        lines.append(f"  if op=={i}{guard} {{ {expr} }} else {{")
        if info.symmetric:
            laws.append(f"law swap{i}(x,y) = step({i},x,y,0)==step({i},y,x,0)")
    return "\n".join([*lines, "  0", "}" * len(OPS), "} else { 0 }", *laws, ""])


def build(work):
    source = work / "columns.kn"
    source.write_text(rules() + (ROOT / "vector.kn").read_text())
    exe = work / "columns"
    kn.run(kn.KERN, "build", source, "--io", "--opt", "-o", exe)
    return exe


class Invalid(ValueError):
    """An edit left the typed or numeric search domain."""


def kind(node):
    return OPS[node[0]].result if node[0] in OPS else "i"


def make(name, *args):
    info = OPS[name]
    if "".join(map(kind, args)) != info.args:
        raise Invalid("wrong operand types")
    if info.symmetric and args[0] > args[1]:
        args = args[::-1]
    return (name, *args)


@lru_cache(maxsize=32768)
def bounds(node):
    name, *children = node
    if name == "arg":
        return -LIMIT, LIMIT
    if name == "lit":
        return children[0], children[0]
    args = list(map(bounds, children))
    span = OPS[name].bounds(*args)
    if min(span) < -WIDE or max(span) > WIDE:
        raise Invalid("outside checked search range")
    return span


def walk(node):
    seen = {}

    def visit(n):
        if n not in seen:
            if n[0] in OPS:
                for child in n[1:]:
                    visit(child)
            seen[n] = len(seen)

    visit(node)
    return seen


def source(node, width, entry="main"):
    nodes = walk(node)
    names = [f"x{i}" for i in range(width)]
    guard = " && ".join(f"-1000000<={n}<=1000000" for n in names)
    lines = [f"fn {entry}({','.join(names)}) = if {guard} {{"]
    refs = {}
    for n, i in nodes.items():
        op = n[0]
        if op == "arg":
            refs[n] = names[n[1]]
        elif op == "lit":
            refs[n] = f"({n[1]})"
        else:
            refs[n] = f"v{i}"
            body = OPS[op].form.format(*(refs[c] for c in n[1:]))
            lines.append(f"  let v{i} = {body};")
    answer = refs[node] if kind(node) == "i" else f"int({refs[node]})"
    return "\n".join([*lines, "  " + answer, "} else { 0 }", ""])


def encode(node, width):
    nodes = walk(node)
    rows = []
    for n in nodes:
        if n[0] in OPS:
            op = CODES.index(n[0])
            fields = [nodes[c] for c in n[1:]]
        else:
            op = -1 if n[0] == "arg" else -2
            fields = [n[1]]
        rows.append((op, *fields, *([0] * (3 - len(fields)))))
    return kn.vector("shape", (1, width)) + kn.table("nodes", ("op", "a", "b", "c"), rows)


def decode(raw, width):
    data = kn.load(raw)
    require(data.get("shape") == (1, width) and 1 <= len(data["nodes"]) <= MAX_NODES, "bad fragment")
    nodes = []
    costs = []
    for r in data["nodes"]:
        op = r["op"]
        cost = 1
        if op == -1:
            require(0 <= r["a"] < width, "bad argument")
            n = ("arg", r["a"])
        elif op == -2:
            require(abs(r["a"]) <= LIMIT, "bad literal")
            n = ("lit", r["a"])
        else:
            require(0 <= op < len(CODES), "bad graph operation")
            name = CODES[op]
            indices = [r[k] for k in "abc"[: len(OPS[name].args)]]
            require(all(0 <= i < len(nodes) for i in indices), "non-topological graph")
            cost += sum(costs[i] for i in indices)
            require(cost <= 128, "fragment too large")
            n = make(name, *(nodes[i] for i in indices))
        costs.append(cost)
        nodes.append(n)
    result = nodes[-1]
    require(kind(result) == "i" and encode(result, width).encode() == raw, "noncanonical fragment")
    bounds(result)
    return result


TOKEN = re.compile(r"\?[a-zA-Z_]\w*:(?:i64|bool)|[a-zA-Z_]\w*|-?\d+|[(),={}]")


def parse(text, width):
    text = re.sub(r"(?:#|//)[^\n]*", "", text)
    parts = TOKEN.findall(text)
    require(
        "".join(parts) == "".join(text.split()) and 1 <= len(parts) <= 128, "unsupported sketch syntax"
    )
    tokens = iter(parts)

    def take(expected=None):
        token = next(tokens, None)
        require(
            token is not None and (expected is None or token == expected),
            f"expected {expected or 'expression'}",
        )
        return token

    take("fn")
    take("main")
    take("(")
    args = []
    for i in range(width):
        if i:
            take(",")
        name = take()
        require(
            name.isidentifier() and name not in args and name not in OPS and name != "if",
            "bad parameter",
        )
        args.append(name)
    take(")")
    take("=")
    holes = {}

    def expression(t):
        word = take()
        if word.startswith("?"):
            name, ty = word.split(":")
            k = "b" if ty == "bool" else "i"
            require(k == t and holes.setdefault(name, k) == k, "wrong hole type")
            return ("hole", name)
        if word == "if":
            require(t == "i", "expected Boolean")
            cond = expression("b")
            take("{")
            left = expression("i")
            take("}")
            take("else")
            take("{")
            right = expression("i")
            take("}")
            return ("choose", cond, left, right)
        if word in OPS:
            require(OPS[word].result == t, "wrong result type")
            take("(")
            children = []
            for i, k in enumerate(OPS[word].args):
                if i:
                    take(",")
                children.append(expression(k))
            take(")")
            return (word, *children)
        require(t == "i", "expected Boolean")
        if word in args:
            return ("arg", args.index(word))
        require(re.fullmatch(r"-?\d+", word) and abs(int(word)) <= LIMIT, "bad literal or name")
        return ("lit", int(word))

    root = expression("i")
    require(next(tokens, None) is None and 1 <= len(holes) <= 8, "expected one to eight typed holes")
    return root, holes


def fill(node, values):
    if node[0] == "hole":
        return values[node[1]]
    if node[0] not in OPS:
        return node
    return make(node[0], *(fill(c, values) for c in node[1:]))


class Columns:
    """One bounded cache per dataset. Append counterexamples by extending old vectors lazily."""

    def __init__(self, exe, rows):
        self.worker = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.rows = rows
        self.cache = {}
        self.stats = Counter()
        self.limit = min(32768, 2000000 // (len(rows) + 32))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.worker.stdin.close()
        self.worker.stdout.close()
        if self.worker.wait(timeout=5) and not exc[0]:
            raise ValueError("column worker failed")

    def get(self, node):
        n = len(self.rows)
        old = self.cache.get(node, ())
        if len(old) == n:
            self.stats["hits"] += 1
            return old
        self.stats["rows"] += n - len(old)
        if node[0] == "arg":
            tail = tuple(row[node[1]] for row in self.rows[len(old) :])
        elif node[0] == "lit":
            tail = (node[1],) * (n - len(old))
        else:
            cols = [self.get(c)[len(old) :] for c in node[1:]]
            size = n - len(old)
            line = struct.Struct(f"<{size}Q")
            raw = struct.pack("<II", CODES.index(node[0]), size)
            for col in cols:
                raw += line.pack(*(x + BIAS for x in col))
            raw += struct.pack("<Q", BIAS) * ((3 - len(cols)) * size)
            self.worker.stdin.write(raw)
            self.worker.stdin.flush()
            reply = self.worker.stdout.read(line.size)
            require(len(reply) == line.size, "missing evaluation result")
            tail = tuple(x - BIAS for x in line.unpack(reply))
        if len(self.cache) >= self.limit and node not in self.cache:
            del self.cache[next(iter(self.cache))]
            self.stats["evictions"] += 1
        self.cache[node] = old + tail
        return self.cache[node]
