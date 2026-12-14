"""Bounded recursion with an external proof judge and an incumbent at every level."""

from dataclasses import dataclass

from synthesis import data as kn, graph as g, lab, learn
from . import compiler, search, tasks

FIELDS = ("task", "seed", "proved", "attempts", "charged", "evaluated", "planned", "checks", "repairs")


@dataclass(frozen=True)
class Policy:
    root: tuple = search.DEFAULT
    ops: tuple = ()

    def encode(self):
        return g.encode(self.root, search.FEATURES) + kn.vector("operators", [len(self.ops), *(
            g.CODES.index(op) for op in self.ops)])

    @classmethod
    def read(cls, path):
        raw = kn.read(path, 4096)
        graph, tag, tail = raw.partition(b"list operators")
        root = g.decode(graph, search.FEATURES)
        ops = kn.load(tag + tail)["operators"]
        kn.require(isinstance(ops, tuple) and 1 <= len(ops) <= 5, "bad operator list")
        count, *codes = ops
        kn.require(count == len(codes) == len(set(codes)) and
                   all(0 <= i < len(g.CODES) for i in codes), "bad operator ids")
        names = tuple(g.CODES[i] for i in codes)
        kn.require(all(g.OPS[name].result == "i" and set(g.OPS[name].args) == {"i"}
                       for name in names), "invalid operator type")
        policy = cls(root, names)
        kn.require(policy.encode().encode() == raw, "noncanonical policy")
        return policy


@dataclass
class Run:
    trials: list
    winners: list

    @property
    def coverage(self):
        return {row[:2] for row in self.trials if row[2]}

    @property
    def cost(self):
        return sum(r[4] for r in self.trials)

    def improves(self, prior):
        return self.coverage > prior.coverage or (
            self.coverage == prior.coverage and self.cost < prior.cost)


def batch(folder, worker, rule, ops, problems, seeds, *, include_compiler=False):
    folder.mkdir()
    trials, winners = [], []
    for i, problem in enumerate(problems):
        rows = tasks.examples(problem)
        for seed in seeds:
            path = folder / f"t{i}s{seed}"
            winner, stats = search.solve(path, worker, rows, tasks.spec(problem), seed, rule, ops)
            trials.append((i, seed, *stats))
            winners.append(winner)
    if include_compiler:
        winner, stats = compiler.index(folder / "index", worker, rule, ops)
        trials.append((len(problems), 1, *stats))
        winners.append(winner)
    (folder / "trials.kn").write_text(kn.table("trials", FIELDS, trials))
    return Run(trials, winners)


def teach(folder, worker, stage, policy, tried, recursive):
    folder.mkdir()
    rule = search.compile_rule(folder / "parent", policy.root, stage)
    # In the control only the scheduling of optimizer mutations is changed.
    order = rule if recursive else lambda facts: 0
    proposals, moved = search.successors(policy.root, order, policy.ops, tried)
    kn.require(len(proposals) == search.CHILDREN, "mutation pool exhausted")
    pool = [(0, policy.root), *proposals]
    totals, results, rules, evidence = [], [], [], []
    for i, (priority, node) in enumerate(pool):
        trial = folder / f"proposal{i}"
        child = search.compile_rule(trial, node, stage)
        result = batch(trial / "train", worker, child, policy.ops, tasks.TRAIN, tasks.DEVELOP,
                       include_compiler=True)
        results.append(result)
        rules.append(child)
        allowed = result.coverage >= results[0].coverage
        solved = len(result.coverage)
        # Disqualify any policy losing a previously proved task and seed.
        totals.append((i, solved if allowed else 0, result.cost, 0))
        evidence.append((i, priority, solved, result.cost, int(allowed)))
        tried.add(node)

    chosen = learn.choose(folder, folder, totals, search.CAP, len(results[0].trials))
    winner = results[chosen]
    kn.require(chosen == 0 or winner.improves(results[0]), "optimizer regressed")
    learned = search.wrappers(winner.winners)
    changed = False
    if learned != policy.ops:
        extra = batch(folder / "vocabulary", worker, rules[chosen], learned, tasks.TRAIN, tasks.DEVELOP,
                      include_compiler=True)
        changed = extra.improves(winner)
        evidence.append((8, 0, len(extra.coverage), extra.cost, int(changed)))
        if changed:
            winner = extra
    candidate = Policy(pool[chosen][1], learned if changed else policy.ops)
    path = folder / "policy.kn"
    path.write_text(candidate.encode())
    kn.run(kn.KERN, "check", path, "--no-solver")
    report = kn.table("tournament", ("id", "priority", "proved", "charged", "eligible"), evidence)
    report += kn.record("decision", dict(selected=chosen, moved=moved, vocabulary=int(changed)))
    report += lab.fingerprint("parent", policy.encode().encode())
    report += lab.fingerprint("winner", path.read_bytes())
    (folder / "decision.kn").write_text(report)
    return candidate, (chosen, moved, int(changed), len(winner.coverage), winner.cost,
                       sum(row[3] for row in evidence))


def train(root, rounds):
    """Do not consult transfer tasks until both policies are immutable."""
    worker = g.build(root)
    stage, info = compiler.rebuild(root / "bootstrap", kn.KERN, worker, None, ())
    stages = [(0, *info)]
    current, control = Policy(), Policy()
    policies, history = [current], []
    seen, linear = {current.root}, {current.root}
    for n in range(1, rounds + 1):
        next_policy, stats = teach(root / f"round{n}", worker, stage, current, seen, True)
        history.append((n, 1, *stats))
        if n == 1:
            control, linear = next_policy, set(seen)
        else:
            control, base = teach(root / f"fixed{n}", worker, stage, control, linear, False)
            history.append((n, 0, *base))
        saved = Policy.read(root / f"round{n}" / "policy.kn")
        kn.require(saved == next_policy, "policy changed when stored")
        rule = search.compile_rule(root / f"active{n}", saved.root, stage)
        stage, info = compiler.rebuild(root / f"compiler{n}", stage, worker, rule, next_policy.ops)
        stages.append((n, *info))
        current = next_policy
        policies.append(current)
        print("round", n, "selection", stats, "priority", current.root, "operators", current.ops, flush=True)
    report = kn.table("generations", ("round", "recursive", "selected", "reordered", "expanded",
                                     "proved", "charged", "training"), history)
    report += kn.table("compilers", ("round", "attempts", "old_table", "new_table",
                                     "old_bytes", "new_bytes", "matched"), stages)
    return worker, stage, policies, control, report
