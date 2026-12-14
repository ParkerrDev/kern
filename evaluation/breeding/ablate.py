"""Post-hoc comparisons. Flip each bit of the already selected policy on the same tasks."""

import argparse
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from synthesis import data as kn
from synthesis import lab

from .accept import CAP, FRESH, expected, fixtures, trial


def compare(reference, out, work):
    data = kn.load((reference / "results.kn").read_bytes())
    protocol = kn.single(data, "protocol")
    kn.require(
        protocol["selected"] == 5
        and protocol["first_seed"] == 7201
        and protocol["seeds"] == 12
        and protocol["cap"] == CAP,
        "requires the frozen fresh experiment",
    )
    original = {
        (r["task"], r["seed"]): r for r in data["trials"] + data["trials_1"] if r["method"] == 2
    }
    out.mkdir()
    rows = []
    policies = [5 ^ (1 << i) for i in range(3)]
    totals = {p: [p, 0, 0, 0, 0, 0, 0] for p in policies}
    for p in policies:
        (out / f"policy{p}.kn").write_text(kn.vector("evolution", (1, p)))
    for i, (name, (width, fn, expr)) in enumerate(FRESH.items()):
        for p in policies:
            folder = out / f"p{p}" / name
            folder.mkdir(parents=True)
            fixtures(folder, width, fn, expr)
            for file in ("train.kn", "test.kn", "spec.kn"):
                kn.require(
                    (folder / file).read_bytes() == (reference / name / file).read_bytes(), "drift"
                )
        for seed in range(7201, 7213):
            order = policies.copy()
            Random(i * 65536 + seed).shuffle(order)
            base = original.pop((i, seed))["proved"]
            for p in order:
                folder = out / f"p{p}" / name
                result = trial(folder, seed, 2, out / f"policy{p}.kn", width, fn)
                source = folder / f"m2s{seed}" / "winner.kn"
                report = kn.load(source.with_name("run.kn").read_bytes())
                stats = kn.single(report, "evolution")
                kn.require(stats["policy"] == p and stats["seed"] == seed, "wrong variant")
                if result[0]:
                    pair = lab.compile_pair(source, work, "--spec", folder / "spec.kn")
                    for arg in (-1000001, -999999, 999999, 1000001):
                        xs = (arg, 7201, -30013)[:width]
                        actual = lab.exercise(pair, *map(str, xs))
                        kn.require(actual == f"{expected(fn, xs)}\n".encode(), "replay failed")
                rows.append((i, seed, p, base, *result))
                counts = (*result[:3], result[0] > base, result[0] < base, result[5])
                for j, count in enumerate(counts, 1):
                    totals[p][j] += count
        print(name, flush=True)
    kn.require(not original, "incomplete pairs")
    text = kn.table(
        "totals",
        ("policy", "proved", "attempts", "evaluated", "gains", "losses", "witnesses"),
        totals.values(),
    )
    text += kn.chunks(
        "trials",
        (
            "task",
            "seed",
            "policy",
            "frozen",
            "proved",
            "attempts",
            "evaluated",
            "duplicates",
            "invalid",
            "witnesses",
            "checks",
            "binary",
            "source",
            "ns",
        ),
        rows,
    )
    path = out / "results.kn"
    path.write_text(text)
    kn.run(kn.KERN, "check", path, "--no-solver")
    print(list(totals.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        compare(args.reference.resolve(), args.output.resolve(), Path(temp))
