"""Summarize fixed study tables. Bootstrap whole seed columns across these fixed tasks."""

import argparse
from pathlib import Path
from random import Random
from statistics import median

from synthesis import data as kn
from synthesis.instrument import ORIGINS

from .profile import FIELDS
from .study import BUDGET, TRANSFER, save


def read(path):
    return [row for block in kn.load(path.read_bytes()).values() for row in block]


def paired(a, b, metric, ratio=False):
    # Compare b against a. Each draw uses the same seeds in every task.
    def group(records):
        result = {}
        for r in records:
            seed = r["seed"]
            result[seed] = result.get(seed, 0) + metric(r)
        return result

    def keys(records):
        return {(r["task"], r["seed"]) for r in records}

    kn.require(keys(a) == keys(b) and len(keys(a)) == len(a), "unmatched task or seed")
    x, y = group(a), group(b)
    kn.require(x.keys() == y.keys() and len(a) == len(b), "unpaired runs")
    pairs = [(x[s], y[s]) for s in sorted(x)]

    def estimate(sample):
        left, right = map(sum, zip(*sample))
        return right / left if ratio else (right - left) * 100 / len(a)

    rng = Random(2309)
    draws = sorted(estimate(rng.choices(pairs, k=len(pairs))) for _ in range(10000))
    return tuple(round(v, 4) for v in (estimate(pairs), draws[249], draws[9749]))


def summarize(trial, repair, confirmations, output):
    runs = [r for name in TRANSFER for r in read(trial / name / "runs.kn")]
    ops = [r for name in TRANSFER for r in read(trial / name / "ops.kn")]
    repairs = read(repair / "results.kn") if (repair / "results.kn").exists() else []
    fixed = {(r["task"], r["seed"], r["policy"]) for r in repairs if r["proof"] == 1}
    (selected,) = kn.load((trial / "frozen.kn").read_bytes())["selected"]
    expected = {(r["task"], r["seed"], r["policy"]) for r in runs if r["proof"] == 0}
    observed = {(r["task"], r["seed"], r["policy"]) for r in repairs}
    kn.require(observed == expected and len(repairs) == len(expected), "incomplete repairs")
    data = ""
    totals, operators, gates = [], [], []
    for p in sorted({0, selected, 8}):
        sub = [r for r in runs if r["policy"] == p]
        totals.append((p, *(sum(r[k] for r in sub) for k in FIELDS)))
        for i, _ in enumerate(ORIGINS):
            subset = [r for r in ops if r["policy"] == p and r["op"] == i]
            if subset:
                operators.append((p, i, *(sum(r[k] for r in subset) for k in FIELDS)))
        for task in [-1, *sorted({r["task"] for r in sub})]:
            subset = [r for r in sub if task == -1 or r["task"] == task]
            gates.append(
                (
                    p,
                    task,
                    len(subset),
                    sum(r["loss"] == 0 for r in subset),
                    sum(r["loss"] == 0 and r["test_misses"] == 0 for r in subset),
                    sum(r["proof"] == 1 for r in subset),
                    sum((r["task"], r["seed"], p) in fixed for r in subset),
                    sum(r["first_fit"] or BUDGET + 1 for r in subset),
                )
            )
    data += kn.table(
        "funnel", ("policy", "task", "trials", "train", "both", "proved", "repaired", "spent"), gates
    )
    data += kn.table("totals", ("policy", *FIELDS), totals)
    data += kn.table("operations", ("policy", "op", *FIELDS), operators)
    a, b = ([r for r in runs if r["policy"] == p] for p in (0, selected))
    print("transfer, paired differences in percentage points or time ratios, 95% seed bootstrap")
    for label, fn in [
        ("training", lambda r: r["loss"] == 0),
        ("proof", lambda r: r["proof"] == 1),
        ("proof with repair", lambda r: r["proof"] == 1 or (r["task"], r["seed"], r["policy"]) in fixed),
    ]:
        print(label, paired(a, b, fn))
    print("full budget time ratio", paired(a, b, lambda r: r["ns"], True))
    print(
        "partial loss cutoff ratio",
        paired(a, [{**r, "ns": r["cut_ns"]} for r in a], lambda r: r["ns"], True),
    )
    clocks = []
    previous = None
    for i, folder in enumerate(confirmations):
        records = read(folder / "results.kn")
        stable = [{k: v for k, v in r.items() if not k.endswith("_ns")} for r in records]
        kn.require(previous is None or previous == stable, "confirmation results changed")
        previous = stable
        for p in (0, 1):
            groups = [[r for r in records if r["policy"] == p and r["early"] == e] for e in (0, 1)]
            print(
                "confirmation",
                i,
                "policy",
                p,
                "elapsed ratio",
                paired(*groups, lambda r: r["elapsed_ns"], True),
            )
            for e, group in enumerate(groups):
                clocks.append(
                    (
                        i,
                        p,
                        e,
                        len(group),
                        sum(r["passed"] == 1 for r in group),
                        sum(r["passed"] == 2 for r in group),
                        *(
                            sum(r[k] for r in group)
                            for k in (
                                "proofs",
                                "resumed",
                                "tokens",
                                "attempts",
                                "search_ns",
                                "elapsed_ns",
                            )
                        ),
                        int(median(r["elapsed_ns"] for r in group)),
                    )
                )
    data += kn.table(
        "confirmation",
        (
            "trial",
            "policy",
            "early",
            "runs",
            "direct",
            "wide",
            "checks",
            "resumed",
            "tokens",
            "attempts",
            "search_ns",
            "elapsed_ns",
            "median_ns",
        ),
        clocks,
    )
    save(output, data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    parser.add_argument("repair", type=Path)
    parser.add_argument("confirmations", type=Path, nargs="+")
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    summarize(args.trial, args.repair, args.confirmations, args.output)
