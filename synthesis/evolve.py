"""A fresh external spec proof and native replay are mandatory for graph publication."""

import json
import struct
import subprocess
from collections import Counter
from time import perf_counter_ns

if __package__:
    from . import breed, cli, lab, solver
    from . import graph as g
else:
    import breed
    import cli
    import graph as g
    import lab
    import solver

kn, require, run = lab.kn, lab.require, lab.run


def read_policy(path):
    data = kn.load(kn.read(path))
    require(
        set(data) == {"evolution"} and isinstance(data["evolution"], tuple),
        "expected an evolution policy",
    )
    version, bits = data["evolution"]
    require(version == 1 and 0 <= bits <= 7, "unsupported evolution policy")
    return bits


def fragments(paths, width, out):
    require(len(paths) <= 16, "at most sixteen fragments")
    result = []
    for i, folder in enumerate(paths):
        raw = kn.read(folder / "graph.kn")
        node = g.decode(raw, width)
        source = out / f"fragment{i}.kn"
        source.write_text(g.source(node, width))
        require(
            source.read_bytes() == kn.read(folder / "winner.kn"), "fragment source differs from graph"
        )
        spec = out / f"fragment{i}_spec.kn"
        spec.write_bytes(kn.read(folder / "spec.kn"))
        run(kn.KERN, "check", source, "--spec", spec)
        result.append(node)
    return result


def frame(*args):
    data = b"".join(str(a).encode() + b"\0" for a in args)
    return struct.pack("<I", len(data)) + data


def certify(path, spec, exe):
    common = (path, "--spec", spec)
    pair = frame("check", *common) + frame("build", *common, "-o", exe)
    result = subprocess.run(
        [kn.KERN, "session"], input=pair, capture_output=True, check=False, timeout=30
    )
    receipts = [json.loads(row) for row in result.stdout.splitlines()]
    require(result.returncode == 0 and len(receipts) == 2, "incomplete proof session")
    if receipts[0]["status"] != 0:
        code, model = solver.check(path, "--spec", spec)
        require(code != 0, "inconsistent proof diagnostics")
        return code, model, 0
    require(receipts[1]["status"] == 0 and exe.is_file(), "verified build failed")
    return 0, {}, int(receipts[1]["proof"] == "hit")


class Judge:
    def __init__(self, work, out, width, laws):
        self.work, self.out, self.width = work, out, width
        self.spec = out / "spec.kn"
        self.params = solver.signature(self.spec.read_text(), "spec")
        require(len(self.params) == width, "specification width mismatch")
        self.laws = laws
        self.safe = set()
        self.stats = Counter()
        self.events = []
        self.cex = []
        self.rule = None

    def incremental(self, node):
        # Each entry is a standalone safety and range obligation on the same input box.
        # Only the partial proof cache is shared. The full external rule is always checked.
        new = []
        for sub in g.walk(node):
            if sub[0] not in g.OPS:
                continue
            if sub in self.safe:
                self.stats["reused"] += 1
            else:
                new.append(sub)
        if not new:
            return
        text = ""
        for i, sub in enumerate(new):
            lo, hi = g.bounds(sub)
            ens = f" ens {min(lo, 0)}<=out<={max(hi, 0)} = if "
            text += g.source(sub, self.width, f"piece{i}").replace(" = if ", ens, 1)
        path = self.work / "obligations.kn"
        path.write_text(text)
        run(kn.KERN, "check", path)
        self.safe.update(new)
        self.stats["new"] += len(new)

    def verify(self, c):
        start = perf_counter_ns()
        self.incremental(c.root)
        path = self.out / f"trial{c.number}.kn"
        path.write_text(g.source(c.root, self.width))
        exe = self.work / f"candidate{c.number}"
        code, model, hit = certify(path, self.spec, exe)
        if not code and self.laws:
            code, _ = solver.check(path, "--strict", "--laws", self.laws)
            if code:
                self.events.append((c.number, code, hit, perf_counter_ns() - start))
                return "stop", None
        self.events.append((c.number, code, hit, perf_counter_ns() - start))
        if not code:
            return "pass", (path, exe)
        if code != 34 or not all(k in model for k in [*self.params, "out"]):
            return "stop", None
        inputs = tuple(model[k] for k in self.params)
        if max(map(abs, inputs)) > g.LIMIT:
            return "stop", None
        if self.rule is None:
            self.rule = solver.relation(self.spec, self.params, self.work)
        answer = solver.answer(self.spec, self.params, inputs, self.rule, self.work)
        require(abs(answer) <= g.LIMIT and answer != model["out"], "invalid refinement")
        self.cex.append((c.number, *inputs, model["out"], answer))
        return "refine", (*inputs, answer)


def replay(exe, data):
    return sum(run(exe, *map(str, row[:-1])) != f"{row[-1]}\n".encode() for row in data)


def trace(out, pop):
    # Keep potentially large lineage tables separate from the summary.
    folder = out / "history"
    folder.mkdir()
    for index in range(0, len(pop.history), 2048):
        path = folder / f"part{index // 2048}.kn"
        path.write_text(
            kn.chunks(
                "attempts",
                ("id", "op", "parent", "donor", "outcome", "loss", "samples", "ns"),
                pop.history[index : index + 2048],
            )
        )
        run(kn.KERN, "check", path, "--no-solver")


def search(work, out, exe, budget, seed, policy, holdout=None, parts=(), full=False, history=True):
    start = perf_counter_ns()
    rows = cli.examples(out / "train.kn")
    width = len(rows[0]) - 1
    require(1 <= budget <= 20000 and budget * (len(rows) + 32) <= 5000000, "excessive graph budget")
    require(1 <= seed < 2**63 and 0 <= policy <= 7, "bad graph settings")
    sketch = g.parse((out / "sketch.kn").read_text(), width) if (out / "sketch.kn").exists() else None
    pop = breed.Population(width, sketch, policy, seed, fragments(parts, width, out), rows)
    laws = out / "laws.kn"
    judge = Judge(work, out, width, laws if laws.exists() else None)
    winner = None
    rescored = 0
    with g.Columns(exe, rows) as cols:
        for number in range(1, budget + 1):
            c = pop.attempt(number, cols)
            if not c or (winner and c.size >= winner[0].size):
                continue
            status, result = judge.verify(c)
            if status == "pass":
                winner = (c, *result)
                pop.ops[pop.lineage[number][0]]["proved"] += 1
                if not full:
                    break
            elif status == "stop" or len(rows) >= 4096 or len(judge.cex) >= 32:
                break
            else:
                require(all(r[:-1] != result[:-1] for r in rows), "training label disagrees with proof")
                rows.append(result)
                rescored += pop.refine(c, cols)
    elapsed = perf_counter_ns() - start
    passed = winner is not None
    held = misses = 0
    if winner:
        c, path, binary = winner
        # Count a shared ancestor once even if both parents descend from it.
        pending = [c.number]
        ancestors = set()
        while pending:
            node = pending.pop()
            if node and node not in ancestors:
                ancestors.add(node)
                operator, parent, donor = pop.lineage[node]
                pop.ops[operator]["ancestors"] += 1
                pending.extend((parent, donor))
        require(replay(binary, rows) == 0, "native training disagreement")
        if holdout:
            lab.capture(holdout, out / "holdout.kn")
            test = cli.examples(out / "holdout.kn")
            development = {r[:-1] for r in rows}
            require(
                all(len(r) == width + 1 and r[:-1] not in development for r in test),
                "holdout width or development overlap",
            )
            held = len(test)
            misses = replay(binary, test)
            passed = not misses
        if passed:
            (out / "graph.kn").write_text(g.encode(c.root, width))
            (out / "winner.kn").write_bytes(path.read_bytes())
            binary.rename(out / "winner")
    totals = sum(pop.ops, Counter())
    require(
        number == totals["invalid"] + totals["duplicate"] + totals["evaluated"]
        and totals["evaluated"] == totals["novel"] + totals["alias"],
        "inconsistent proposal counts",
    )
    report = {
        "seed": seed,
        "policy": policy,
        "full": int(full),
        "attempts": number,
        "evaluated": totals["evaluated"],
        "duplicates": totals["duplicate"],
        "invalid": totals["invalid"],
        "novel": totals["novel"],
        "alias": totals["alias"],
        "leads": totals["led"],
        "cell_hits": cols.stats["hits"],
        "computed": cols.stats["rows"],
        "evicted": cols.stats["evictions"],
        "rescored": rescored,
        "obligations": judge.stats["new"],
        "reused": judge.stats["reused"],
        "proofs": len(judge.events),
        "witnesses": len(judge.cex),
        "proved_at": winner[0].number if winner else 0,
        "nodes": winner[0].size if winner else 0,
        "held": held,
        "misses": misses,
        "ns": elapsed,
    }
    text = kn.record("evolution", report)
    text += kn.table(
        "operations",
        ("id", *breed.FIELDS),
        [(i, *(op[k] for k in breed.FIELDS)) for i, op in enumerate(pop.ops)],
    )
    if judge.events:
        text += kn.table("checks", ("proposal", "error", "session_hit", "ns"), judge.events)
    if judge.cex:
        text += kn.table(
            "refuted", ("proposal", *(f"x{i}" for i in range(width)), "actual", "expected"), judge.cex
        )
    if history:
        trace(out, pop)
    return text, passed, report


def evolve(args, work, out):
    for field in ("train", "spec", "sketch", "laws", "policy"):
        path = getattr(args, field)
        if path:
            lab.capture(path, out / (field + ".kn"))
    policy = read_policy(out / "policy.kn") if args.policy else 0
    exe = g.build(work)
    text, passed, _ = search(
        work, out, exe, args.budget, args.seed, policy, args.holdout, args.fragment, args.full
    )
    return text, passed
