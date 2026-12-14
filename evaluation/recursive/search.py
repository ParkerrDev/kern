"""Rank typed programs and mutations of the ranker with the same native Kern function."""

from collections import Counter
from functools import lru_cache
from itertools import product

from synthesis import breed, evolve, graph as g
from synthesis import data as kn

CAP = 128
DEFAULT = ("lit", 0)
FEATURES = 3
CHILDREN = 7


def features(node, width):
    """Structural facts only. No examples, reference answers or task identity."""
    nodes = g.walk(node)
    distinct = sum(n[0] == "arg" for n in nodes)
    occurrences = sum(n[0] == "arg" for _, n in breed.edges(node))
    return width - distinct, sum(n[0] in g.OPS for n in nodes), occurrences - distinct


def compile_rule(folder, root, compiler):
    """The new compiler may generate code. The original checker must independently agree."""
    folder.mkdir()
    breed.finite(root)
    src = folder / "priority.kn"
    src.write_text(g.source(root, FEATURES))
    (folder / "graph.kn").write_text(g.encode(root, FEATURES))
    exe = folder / "priority"
    kn.run(compiler, "build", src, "-o", exe)
    if compiler != kn.KERN:
        original = folder / "original"
        kn.run(kn.KERN, "build", src, "-o", original)
        kn.require(original.read_bytes() == exe.read_bytes(), "compiler changed priority code")

    @lru_cache(maxsize=512)
    def score(facts):
        return int(kn.run(exe, *map(str, facts)))

    return score


def wrappers(winners):
    """Extract one-input contexts from proved programs, preserving repeated uses."""
    counts = Counter()
    for winner in winners:
        if winner is None:
            continue
        for n in g.walk(winner):
            if n[0] in g.OPS and g.kind(n) == "i" and len(set(n[1:])) == 1:
                if n[0] != "sat" and g.kind(n[1]) == "i":
                    counts[n[0]] += 1
    return tuple(sorted(counts, key=lambda op: (-counts[op], g.CODES.index(op)))[:4])


def expand(root, ops):
    for op in ops:
        child = g.make(op, *([root] * len(g.OPS[op].args)))
        try:
            breed.finite(child)
        except g.Invalid:
            continue
        yield child


def order(pop, rule, ops):
    """Reorder the existing seed stream. Genetic edits still run in the usual slots."""
    if rule is None:
        return 0
    width = len(pop.inputs)
    original = list(pop.plans)
    plans = []
    seen = set()
    for source, values in original:
        root = values["?out"]
        if root in seen:
            continue
        plans.append((source, values))
        seen.add(root)
        if len(root) == 3 and root[0] in g.OPS and all(x[0] == "arg" for x in root[1:]):
            for child in expand(root, ops):
                if child not in seen:
                    plans.append((7, {"?out": child}))
                    seen.add(child)
    plans.sort(key=lambda p: rule(features(p[1]["?out"], width)))
    pop.plans = iter(plans)
    return len(plans)


def mutations(parent, ops):
    atoms = [("arg", i) for i in range(FEATURES)]
    yield from atoms
    yield from expand(parent, ops)
    for op, atom in product(("add", "sub", "min", "max", "mul"), atoms):
        yield g.make(op, parent, atom)
        if op == "sub":
            yield g.make(op, atom, parent)
    for a, b in product(atoms, repeat=2):
        for op in ("add", "sub", "min", "max"):
            yield g.make(op, a, b)


def successors(parent, rule, ops, tried):
    """The active program decides which of its own rewrites get development trials."""
    pool = []
    for node in dict.fromkeys(mutations(parent, ops)):
        if node in tried:
            continue
        try:
            breed.finite(node)
        except g.Invalid:
            continue
        pool.append((rule(features(node, FEATURES)), node))
    ranked = sorted(pool, key=lambda item: item[0])
    return ranked[:CHILDREN], sum(a != b for a, b in zip(pool, ranked, strict=True))


def solve(folder, worker, rows, spec, seed, rule, ops, cap=CAP):
    """Reuse the graph engine, its independent proof judge and counterexample repair."""
    folder.mkdir()
    (folder / "spec.kn").write_text(spec)
    width = len(rows[0]) - 1
    rows = list(rows)
    kn.require(1 <= width <= 3 and 1 <= cap <= 4096, "unsupported search bounds")
    pop = breed.Population(width, None, 5, seed, (), rows)
    planned = order(pop, rule, ops)
    judge = evolve.Judge(folder, folder, width, None)
    winner = None
    with g.Columns(worker, rows) as columns:
        for attempt in range(1, cap + 1):
            c = pop.attempt(attempt, columns)
            if not c:
                continue
            status, result = judge.verify(c)
            if status == "pass":
                src, exe = result
                kn.require(evolve.replay(exe, rows) == 0, "native replay disagreement")
                winner = c.root
                (folder / "winner.kn").write_bytes(src.read_bytes())
                (folder / "graph.kn").write_text(g.encode(winner, width))
                break
            if status != "refine" or len(judge.cex) > 32:
                break
            kn.require(all(r[:-1] != result[:-1] for r in rows), "counterexample conflict")
            rows.append(result)
            pop.refine(c, columns)
    counters = sum(pop.ops, Counter())
    kn.require(attempt == sum(counters[k] for k in ("invalid", "duplicate", "evaluated")),
               "proposal accounting disagreement")
    return winner, (int(winner is not None), attempt, attempt if winner else cap,
                    counters["evaluated"], planned, len(judge.events), len(judge.cex))
