"""Freeze the two searches before transfer. Rebuild every success for two architectures."""

from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns

from synthesis import data as kn, graph as g, lab
from . import loop, search, tasks

ROOT = kn.KERN.parent
HERE = Path(__file__).resolve().parent
METHODS = ("policy5", "first", "fixed", "priority", "vocabulary", "recursive")


def pin():
    files = {kn.KERN, lab.CROSS, ROOT / ".venv/bin/z3"}
    for directory in ("src", "native", "evaluation/selfhost", "evaluation/recursive", "synthesis"):
        for path in (ROOT / directory).rglob("*"):
            if path.suffix in (".py", ".s", ".inc", ".kn") and "evidence" not in path.parts:
                files.add(path)
    data = sha256()
    for path in sorted(files):
        data.update(str(path.relative_to(ROOT)).encode() + b"\0")
        data.update(sha256(path.read_bytes()).digest())
    return lab.fingerprint("inputs", data.digest())


def freeze(root, policies, control):
    current = policies[-1]
    frozen = (policies[0], policies[1], control, loop.Policy(current.root),
              loop.Policy(ops=current.ops), current)
    hashes = ""
    for name, policy in zip(METHODS, frozen, strict=True):
        path = root / (name + ".kn")
        path.write_text(policy.encode())
        hashes += lab.fingerprint(name, path.read_bytes())
    (root / "frozen.kn").write_text(hashes)
    return hashes


def transfer(root, directory, worker, compiler, problems, seeds, methods):
    """Only read policy files here. No transfer score can enter train()."""
    times = []
    for method in methods:
        name = METHODS[method]
        start = perf_counter_ns()
        policy = loop.Policy.read(root / (name + ".kn"))
        rule = search.compile_rule(directory / (name + "_rule"), policy.root, compiler)
        result = loop.batch(directory / name, worker, rule if method else None, policy.ops,
                            problems, seeds)
        times.append((method, perf_counter_ns() - start))
        print(name, len(result.coverage), result.cost, flush=True)
    return kn.table("elapsed", ("method", "wall_ns"), times)


def replay(path, task, compiler):
    source = path / "winner.kn"
    spec = path / "spec.kn"
    graph = g.decode((path / "graph.kn").read_bytes(), task[0])
    kn.require(source.read_text() == g.source(graph, task[0]), "graph and source disagree")
    kn.require(spec.read_text() == tasks.spec(task), "external spec drift")
    pair = lab.compile_pair(source, path, "--spec", spec)
    for exe, tool in (("reference", kn.KERN), ("experimental", compiler)):
        kn.run(tool, "build", source, "--spec", spec, "-o", path / exe)
        kn.require((path / exe).read_bytes() == pair[0].read_bytes(), "compiled outputs differ")
    rows = tasks.reserved(task)
    for row in rows:
        answer = lab.exercise(pair, *map(str, row[:-1]))
        kn.require(answer == f"{row[-1]}\n".encode(), "reserved output mismatch")
    return len(rows)


def audit(root, compiler, problems, seeds, methods):
    results, paired = [], []
    reference = set()
    for method in methods:
        name = METHODS[method]
        directory = root / name
        data = kn.load((directory / "trials.kn").read_bytes())
        rows = data["trials"]
        ids = [(t, s) for t in range(len(problems)) for s in seeds]
        kn.require([(r["task"], r["seed"]) for r in rows] == ids, "trial coverage changed")
        covered, replayed = set(), 0
        for row in rows:
            t, seed, passed = row["task"], row["seed"], row["proved"]
            path = directory / f"t{t}s{seed}"
            kn.require(passed in (0, 1) and passed == (path / "winner.kn").is_file(), "verdict drift")
            kn.require(0 <= row["evaluated"] <= row["attempts"] <= search.CAP and
                       row["charged"] == (row["attempts"] if passed else search.CAP), "invalid cost")
            if passed:
                covered.add((t, seed))
                replayed += replay(path, problems[t], compiler)
            paired.append((method, *(row[k] for k in loop.FIELDS)))
        if method == 0:
            reference = covered
        results.append((method, len(covered), len(covered-reference), len(reference-covered),
                        *(sum(row[k] for row in rows) for k in ("attempts", "charged", "evaluated",
                                                               "planned", "checks", "repairs")),
                        replayed))
    return (kn.table("transfer", ("method", "proved", "gained", "lost", "attempts", "charged",
                                  "evaluated", "planned", "checks", "repairs", "replays"), results)
            + kn.table("trials", ("method", *loop.FIELDS), paired))


def gate(folder, report, previous, proposed):
    rows = kn.load(report.encode())["trials"]
    def select(method):
        return {(r["task"], r["seed"]): (r["proved"], r["charged"])
                for r in rows if r["method"] == method}
    old, new = select(previous), select(proposed)
    kn.require(old and old.keys() == new.keys(), "unpaired gate")
    pairs = [(old[k][0], new[k][0], old[k][1], new[k][1], int(old[k][0] > new[k][0]))
             for k in old]
    text = kn.table("pairs", ("prior", "candidate", "oldcost", "newcost", "lost"), pairs)
    path = folder / f"gate{previous}_{proposed}.kn"
    path.write_text(text + (HERE / "gate.kn").read_text())
    app = path.with_suffix("")
    kn.run(kn.KERN, "build", path, "-o", app)
    passed = int(kn.run(app))
    wins = lambda items: {k for k, v in items.items() if v[0]}
    cost = lambda items: sum(v[1] for v in items.values())
    check = wins(new) > wins(old) or (wins(new) == wins(old) and cost(new) < cost(old))
    kn.require(passed == int(check), "gate disagreement")
    return previous, proposed, passed


def evaluate(root, directory, worker, stage, problems, seeds, methods):
    times = transfer(root, directory, worker, stage, problems, seeds, methods)
    report = audit(directory, stage, problems, seeds, methods)
    decisions = [gate(directory, report, 0, 1), gate(directory, report, 1, 5)]
    if 2 in methods:
        decisions.append(gate(directory, report, 2, 5))
    return report + times + kn.table("gate", ("prior", "candidate", "passed"), decisions)


def select(reports):
    # One-way veto. Neither test set can supply examples or mutations to training.
    checks = []
    for report in reports:
        rows = kn.load(report.encode())["gate"]
        kn.require([(r["prior"], r["candidate"]) for r in rows] == [(0, 1), (1, 5), (2, 5)]
                   and all(r["passed"] in (0, 1) for r in rows), "incomplete gate")
        checks.append([r["passed"] for r in rows])
    kn.require(len(checks) == 2, "need transfer and confirmation")
    if not all(row[0] for row in checks):
        return 0
    return 5 if all(all(row) for row in checks) else 1


def study(root, rounds):
    kn.require(Path.cwd() == ROOT and 2 <= rounds <= 4, "run from the Kern root with 2 to 4 rounds")
    root.mkdir()
    inputs = pin()
    start = perf_counter_ns()
    worker, stage, policies, control, report = loop.train(root, rounds)
    frozen = freeze(root, policies, control)
    elapsed = perf_counter_ns() - start
    report += evaluate(root, root, worker, stage, tasks.TRANSFER, tasks.TEST, range(len(METHODS)))
    confirm = root / "confirmation"
    confirm.mkdir()
    extra = evaluate(root, confirm, worker, stage, tasks.CONFIRM, tasks.REPEAT, (0, 1, 2, 5))
    kn.require(inputs == pin(), "inputs changed during the run")
    for name in METHODS:
        kn.require(lab.fingerprint(name, (root / (name + ".kn")).read_bytes()) in frozen,
                   "policy changed during the run")
    report += inputs + frozen + lab.fingerprint("stage", stage.read_bytes())
    report += kn.record("training", {"wall_ns": elapsed})
    accepted = select((report, extra))
    report += kn.record("recommendation", {"method": accepted})
    (confirm / "results.kn").write_text(extra + inputs + frozen)
    kn.run(kn.KERN, "check", confirm / "results.kn", "--no-solver")
    pending = root / "pending.kn"
    pending.write_text(report)
    kn.run(kn.KERN, "check", pending, "--no-solver")
    pending.rename(root / "results.kn")
    if accepted:
        (root / "recommended.kn").write_bytes((root / (METHODS[accepted] + ".kn")).read_bytes())
    print(root / "results.kn")
