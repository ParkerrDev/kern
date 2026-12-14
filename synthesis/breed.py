"""Bounded genetic search over the live edges of typed expression graphs."""

from collections import Counter, deque
from dataclasses import dataclass
from itertools import product
from random import Random
from time import perf_counter_ns

if __package__:
    from . import graph as g
else:
    import graph as g


# Operator numbers are part of the output tables.
OPERATORS = ("seed", "enumerate", "wrap", "substitute", "crossover", "branch", "arithmetic", "fragment")
FIELDS = (
    "attempts",
    "invalid",
    "duplicate",
    "evaluated",
    "alias",
    "novel",
    "entered",
    "led",
    "proved",
    "ancestors",
    "ns",
)


def edges(node):
    yield (), node
    if node[0] in g.OPS:
        for i, child in enumerate(node[1:], 1):
            for path, part in edges(child):
                yield (i, *path), part


def replace(node, path, new):
    if not path:
        return new
    i, *rest = path
    children = list(node[1:])
    children[i - 1] = replace(node[i], rest, new)
    return g.make(node[0], *children)


def arithmetic(node, saturating):
    op = node[0]
    if op not in g.OPS:
        return node
    children = [arithmetic(x, saturating) for x in node[1:]]
    if op == "sat" and not saturating:
        return children[0]
    value = g.make(op, *children)
    return g.make("sat", value) if saturating and op in ("add", "sub", "mul") else value


@dataclass
class Candidate:
    number: int
    root: tuple
    values: dict
    size: int
    loss: int = 0

    def rank(self):
        return self.loss, self.size, self.number


def finite(node):
    # Bound expanded occurrences as well as distinct nodes before recursion or hashing.
    for i, _ in enumerate(edges(node)):
        if i >= 128:
            raise g.Invalid("expanded expression limit")
    size = len(g.walk(node))
    if size > g.MAX_NODES:
        raise g.Invalid("node limit")
    g.bounds(node)
    return size


class Population:
    def __init__(self, width, sketch, policy, seed, fragments, rows):
        self.rng = Random(seed)
        self.policy = policy
        self.pattern, self.holes = sketch or (("hole", "?out"), {"?out": "i"})
        self.auto = sketch is None
        self.inputs = [("arg", i) for i in range(width)]
        self.leaves = self.inputs + [("lit", k) for k in (0, 1, -1, 2, 3)]
        self.parts = list(fragments)
        self.rows = tuple(rows)
        self.plans = iter(self.initial())
        self.archive = {}
        self.best = None
        self.repairs = deque()
        self.ops = [Counter() for _ in OPERATORS]
        self.history = []
        self.lineage = {}
        self.recent = {}
        self.reset()

    def reset(self):
        self.seen = set()
        self.behaviors = set()
        self.best = None
        self.archive.clear()
        self.recent.clear()

    def initial(self):
        # Fill a Boolean hole with comparisons, never with an implicit integer.
        predicates = [
            g.make("gt", a, b) for a in self.inputs for b in self.inputs + [("lit", 0)] if a != b
        ]
        predicates.extend(g.make("gt", ("lit", 0), a) for a in self.inputs)
        choices = [self.inputs if k == "i" else predicates for k in self.holes.values()]
        for vals in product(*choices):
            yield 0, dict(zip(self.holes, vals, strict=True))
            if len(self.holes) > 1 and not self.policy & 1:
                break
        if len(self.holes) != 1:
            return
        name, t = next(iter(self.holes.items()))
        if t != "i":
            return
        for frag in self.parts:
            yield 7, {name: frag}
        if not self.policy & 1:
            return
        for a in self.inputs:
            for op in ("abs", "neg"):
                yield 1, {name: g.make(op, a)}
        # Infer a one-variable affine seed from two distinct rows. Check it like any other proposal.
        if len(self.inputs) == 1 and len(self.rows) > 1:
            (x, a), (y, b) = self.rows[:2]
            m, r = divmod(a - b, x - y)
            k = a - m * x
            if r == 0 and max(abs(m), abs(k)) <= g.LIMIT:
                yield 1, {name: g.make("add", g.make("mul", ("lit", m), self.inputs[0]), ("lit", k))}
        binary = []
        for a, b in product(self.inputs, repeat=2):
            for op in ("add", "sub", "mul", "min", "max"):
                if (g.OPS[op].symmetric and b < a) or (a == b and op in ("sub", "min", "max")):
                    continue
                n = g.make(op, a, b)
                binary.append(n)
                yield 1, {name: n}
        # Explore a comparison with both arms attached. Prefer independent arms.
        for a in self.inputs:
            arms = [x for x in self.inputs if x != a]
            for x, y in product(arms, repeat=2):
                if x != y:
                    yield 1, {name: g.make("choose", g.make("gt", a, ("lit", 0)), x, y)}
                    yield 1, {name: g.make("choose", g.make("gt", ("lit", 0), a), x, y)}
        for n in binary:
            yield 1, {name: g.make("abs", n)}
            for arg in self.inputs:
                for op in ("add", "sub", "min", "max", "mul"):
                    yield 1, {name: g.make(op, n, arg)}

    def parent(self):
        pool = list(self.archive.values())
        return (
            self.best
            if self.rng.randrange(4) == 0
            else min(self.rng.choices(pool, k=2), key=Candidate.rank)
        )

    def operator(self):
        options = [2, 3, 4, 5, 6]
        if self.parts:
            options.append(7)
        if not self.policy & 2 or self.rng.randrange(4) == 0:
            return self.rng.choice(options)

        # Discount old observations by keeping only the last 32 outcomes per operator.
        def rate(i):
            tail = self.recent.get(i, ())
            return (sum(tail) + 4) / (len(tail) + 1)

        return max(options, key=rate)

    def atom(self):
        return self.rng.choice(self.inputs if self.rng.randrange(2) else self.leaves)

    def edit(self, op, old, donor):
        t = g.kind(old)
        choose = self.rng.choice
        if op == 4:
            pool = [n for root in donor.values.values() for _, n in edges(root) if g.kind(n) == t]
            if pool:
                return choose(pool)
        if t == "b":
            if op == 2:
                return g.make(choose(("gt", "eq")), old[2], old[1])
            return g.make(choose(("gt", "eq")), self.atom(), self.atom())
        if op == 2:
            name = choose(("abs", "neg", "add", "sub", "mul", "min", "max", "sat"))
            if len(g.OPS[name].args) == 1:
                return g.make(name, old)
            args = (old, self.atom())
            return g.make(name, *(args if self.rng.randrange(2) else args[::-1]))
        if op == 5:
            condition = g.make(choose(("gt", "eq")), self.atom(), self.atom())
            return g.make("choose", condition, old, self.atom())
        if op == 6:
            return arithmetic(old, bool(self.rng.randrange(2)))
        if op == 7:
            return choose(self.parts)
        return self.atom()

    def proposal(self, number):
        if self.repairs:
            return self.repairs.popleft()
        if number <= 64 or (self.policy & 1 and number % 3 != 0):
            plan = next(self.plans, None)
            if plan:
                return (*plan, 0, 0)
        if not self.best:
            vals = {
                h: self.atom() if t == "i" else g.make("gt", self.atom(), self.atom())
                for h, t in self.holes.items()
            }
            return 0, vals, 0, 0
        parent = self.parent()
        vals = parent.values.copy()
        key = self.rng.choice(list(vals))
        path, old = self.rng.choice(list(edges(vals[key])))
        op = self.operator()
        donor = self.parent() if op == 4 else None
        vals[key] = replace(vals[key], path, self.edit(op, old, donor))
        return op, vals, parent.number, donor.number if donor else 0

    def candidate(self, number, values, repair=False):
        for part in values.values():
            finite(part)
        root = g.fill(self.pattern, values)
        size = finite(root)
        if self.auto:
            if not repair and not self.policy & 4:
                root = arithmetic(root, True)
            lo, hi = g.bounds(root)
            if lo < -g.LIMIT or hi > g.LIMIT:
                root = g.make("sat", root)
            size = finite(root)
        return Candidate(number, root, values, size)

    def score(self, c, cols):
        vector = cols.get(c.root)
        c.loss = sum(abs(y - r[-1]) for y, r in zip(vector, cols.rows, strict=True))
        key = (c.root[0], c.size)
        entered = key not in self.archive or c.rank() < self.archive[key].rank()
        if entered:
            self.archive[key] = c
        lead = not self.best or c.rank() < self.best.rank()
        if lead:
            self.best = c
        novel = vector not in self.behaviors
        self.behaviors.add(vector)
        self.seen.add(c.root)
        return entered, lead, novel

    def refine(self, c, cols):
        # Recompute archive scores against the new column. Cached prefixes remain valid.
        archive = list(self.archive.values())
        self.reset()
        for saved in archive:
            self.score(saved, cols)
        for sat in (False, True):
            self.repairs.append((6, {h: arithmetic(v, sat) for h, v in c.values.items()}, c.number, 0))
        return len(archive)

    def attempt(self, number, cols):
        start = perf_counter_ns()
        repair = bool(self.repairs)
        op, values, parent, donor = self.proposal(number)
        stats = self.ops[op]
        stats["attempts"] += 1
        self.lineage[number] = (op, parent, donor)
        reward = 0
        result = None
        loss = -1
        outcome = 0
        try:
            c = self.candidate(number, values, repair or op == 7)
            if c.root in self.seen:
                stats["duplicate"] += 1
                outcome = 1
            else:
                entered, lead, novel = self.score(c, cols)
                stats["evaluated"] += 1
                stats["novel" if novel else "alias"] += 1
                stats["entered"] += int(entered)
                stats["led"] += int(lead)
                loss = c.loss
                reward = 4 * lead + 2 * entered + novel
                outcome = 2 + int(entered) + int(lead)
                if not loss:
                    result = c
        except g.Invalid:
            stats["invalid"] += 1
        elapsed = perf_counter_ns() - start
        stats["ns"] += elapsed
        self.recent.setdefault(op, deque(maxlen=32)).append(reward)
        self.history.append((number, op, parent, donor, outcome, loss, len(cols.rows), elapsed))
        return result
