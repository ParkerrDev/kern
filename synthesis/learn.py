"""Freeze a bounded policy after a tournament on independent development specifications."""

from random import Random

if __package__:
    from . import evolve, graph, lab
else:
    import evolve
    import graph
    import lab

kn, require, run = lab.kn, lab.require, lab.run


def choose(work, out, totals, budget, trials):
    # A single missing proof costs more than all attempts in the tournament.
    data = kn.record("limits", {"cap": budget, "trials": trials})
    data += kn.table("policies", ("id", "solved", "attempts", "nodes"), totals)
    data += """
fn cost(i) req 0<=i<8 =
  (limits_trials[0]-policies_solved[i]) * (1+limits_trials[0]*limits_cap[0]) + policies_attempts[i]
fn pick(a,b) req 0<=a<b<8 ens a<=out<=b =
  if cost(a)<cost(b) || (cost(a)==cost(b) && policies_nodes[a]<=policies_nodes[b]) { a } else { b }
fn main() = pick(pick(pick(0,1),pick(2,3)),pick(pick(4,5),pick(6,7)))
"""
    path = out / "selector.kn"
    path.write_text(data)
    run(kn.KERN, "build", path, "-o", work / "select")
    best = int(run(work / "select"))
    require(best == min(totals, key=lambda t: (-t[1], t[2], t[3], t[0]))[0], "selection disagreement")
    return best


def learn(args, work, out):
    tasks = sorted(args.directory.glob("*.train.kn"))
    require(
        1 <= len(tasks) <= 16 and 1 <= args.seeds <= 8 and 1 <= args.seed < 2**63 - args.seeds,
        "expected 1 to 16 development tasks and 1 to 8 seeds",
    )
    require(1 <= args.budget <= 4096, "learning budget must be 1 to 4096 per task, seed and policy")
    inputs = []
    for i, task in enumerate(tasks):
        name = task.name.removesuffix(".train.kn")
        files = {}
        for suffix in ("train", "spec", "sketch", "laws"):
            path = task.with_name(name + "." + suffix + ".kn")
            if suffix in ("train", "spec") or path.exists():
                raw = kn.read(path)
                (out / f"task{i}_{suffix}.kn").write_bytes(raw)
                files[suffix] = raw
        inputs.append(files)
    exe = graph.build(work)
    totals = [[p, 0, 0, 0] for p in range(8)]
    records = []
    for i, files in enumerate(inputs):
        for seed in range(args.seed, args.seed + args.seeds):
            order = list(range(8))
            Random(seed + i * 65536).shuffle(order)
            for p in order:
                trial = out / f"t{i}s{seed}p{p}"
                trial.mkdir()
                for key, data in files.items():
                    (trial / (key + ".kn")).write_bytes(data)
                scratch = work / trial.name
                scratch.mkdir()
                text, passed, r = evolve.search(scratch, trial, exe, args.budget, seed, p, history=False)
                (trial / "run.kn").write_text(text + kn.vector("accepted", [int(passed)]))
                records.append(
                    (
                        i,
                        seed,
                        p,
                        int(passed),
                        r["attempts"],
                        r["evaluated"],
                        r["computed"],
                        r["proofs"],
                        r["witnesses"],
                        r["nodes"],
                        r["ns"],
                    )
                )
                totals[p][1] += int(passed)
                totals[p][2] += r["attempts"] if passed else args.budget
                totals[p][3] += r["nodes"] if passed else 0
    best = choose(work, out, totals, args.budget, len(tasks) * args.seeds)
    valid = totals[best][1] > 0
    if valid:
        (out / "policy.kn").write_text(kn.vector("evolution", (1, best)))
    text = kn.record(
        "training",
        {
            "selected": best if valid else -1,
            "tasks": len(tasks),
            "seeds": args.seeds,
            "trials": len(records),
            "attempts": sum(r[4] for r in records),
        },
    )
    text += kn.table("policies", ("id", "proved", "charged", "nodes"), totals)
    text += kn.chunks(
        "trials",
        (
            "task",
            "seed",
            "policy",
            "proved",
            "attempts",
            "evaluated",
            "computed",
            "proofs",
            "witnesses",
            "nodes",
            "ns",
        ),
        records,
    )
    return text, valid
