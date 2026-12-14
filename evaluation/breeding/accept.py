"""Fit a policy from development tasks, freeze it, then evaluate two independent controls."""

import argparse
import subprocess
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from time import perf_counter_ns

from synthesis import data as kn
from synthesis import lab
from synthesis.evolve import read_policy

ROOT = kn.KERN.parent
DEV = ROOT / "examples/synthesis/evolve/development"
CAP = 256
SEEDS = range(6101, 6113)
TASKS = {
    "minimum_plus": (3, lambda x, y, z: min(x, y) + z, "min(x,y)+z"),
    "three_sum": (3, lambda x, y, z: x + y + z, "x+y+z"),
    "absolute_product": (2, lambda x, y: abs(x * y), "max(x*y,-(x*y))"),
    "positive_sum": (2, lambda x, y: max(x + y, 0), "max(x+y,0)"),
    "reflected_maximum": (2, lambda x, y: -max(x, y), "min(-x,-y)"),
    "square_offset": (2, lambda x, y: x * x + y, "x*x+y"),
    "maximum_minus": (3, lambda x, y, z: max(x, y) - z, "max(x,y)-z"),
    "difference_product": (3, lambda x, y, z: (x - y) * z, "(x-y)*z"),
}


# Frozen after the interval change. Never passed to learn.
FRESH = {
    "sum_product": (3, lambda x, y, z: (x + y) * z, "(x+y)*z"),
    "sum_ceiling": (3, lambda x, y, z: min(x + y, z), "min(x+y,z)"),
    "square_minus": (2, lambda x, y: x * x - y, "x*x-y"),
    "negative_product": (2, lambda x, y: -x * y, "-(x*y)"),
    "absolute_minimum": (2, lambda x, y: abs(min(x, y)), "max(min(x,y),-min(x,y))"),
    "offset_floor": (3, lambda x, y, z: max(x - y, z), "max(x-y,z)"),
    "square_gap": (2, lambda x, y: (x - y) ** 2, "(x-y)*(x-y)"),
    "product_span": (3, lambda x, y, z: abs(x * y - z), "max(x*y-z,z-x*y)"),
}


def expected(fn, args):
    if max(map(abs, args)) > 1000000:
        return 0
    return max(-1000000, min(1000000, fn(*args)))


def fixtures(folder, width, fn, expr):
    names = "xyz"[:width]
    guard = " && ".join(f"-1000000<={a}<=1000000" for a in names)
    (folder / "spec.kn").write_text(
        f"spec({','.join(names)}) = out == if {guard} "
        f"{{ clamp({expr},-1000000,1000000) }} else {{ 0 }}\n"
    )
    for key, values in [("train", (-4, -1, 2, 5)), ("test", (-11, 3, 8))]:
        rows = [(*xs, expected(fn, xs)) for xs in product(values, repeat=width)]
        (folder / f"{key}.kn").write_text(kn.table("samples", (*names, "expected"), rows))


def trial(folder, seed, method, policy, width, fn):
    output = folder / f"m{method}s{seed}"
    cmd = [
        kn.KERN,
        "synth",
        "evolve" if method else "search",
        folder / "train.kn",
        "--spec",
        folder / "spec.kn",
        "--holdout",
        folder / "test.kn",
        "--budget",
        str(CAP),
        "--seed",
        str(seed),
        "-o",
        output,
    ]
    if method == 2:
        cmd.extend(["--policy", policy])
    start = perf_counter_ns()
    proc = subprocess.run(cmd, capture_output=True, timeout=60, check=False)
    elapsed = perf_counter_ns() - start
    kn.require(proc.returncode in (0, 1) and (output / "run.kn").is_file(), proc.stderr.decode())
    kn.require(proc.stdout == (output / "run.kn").read_bytes(), "missing result")
    data = kn.load(proc.stdout)
    stats = kn.single(data, "evolution" if method else "counters")
    accepted = kn.single(data, "verdict" if method else "result")["accepted"]
    kn.require(accepted == (proc.returncode == 0) and 1 <= stats["attempts"] <= CAP, "bad outcome")
    checks = size = source_bytes = 0
    if accepted:
        source = output / "winner.kn"
        app = output / "winner"
        independent = folder / "recheck"
        kn.run(kn.KERN, "build", source, "--spec", folder / "spec.kn", "-o", independent)
        kn.require(independent.read_bytes() == app.read_bytes(), "image drift")
        size = app.stat().st_size
        source_bytes = source.stat().st_size
        cases = list(product((-1000000, 0, 1000000), repeat=width)) + [
            (-(2**63),) * width,
            (2**63 - 1,) * width,
        ]
        for args in cases:
            actual = kn.run(app, *map(str, args))
            kn.require(actual == f"{expected(fn, args)}\n".encode(), "incorrect result")
            checks += 1
    else:
        kn.require(
            not (output / "winner.kn").exists() and not (output / "winner").exists(), "published failure"
        )
    return (
        accepted,
        stats["attempts"],
        stats["evaluated" if method else "evaluations"],
        stats["duplicates"],
        stats.get("invalid", 0),
        stats.get("witnesses", 0),
        checks,
        size,
        source_bytes,
        elapsed,
    )


def validate(out, fresh=False):
    tasks, seeds = (FRESH, range(7201, 7213)) if fresh else (TASKS, SEEDS)
    out.mkdir()
    files = [
        kn.KERN,
        Path(__file__),
        *sorted(lab.HERE.glob("*.kn")),
        *sorted(lab.HERE.glob("*.py")),
        *sorted(DEV.glob("*.kn")),
    ]

    def identity():
        return b"".join(sha256(p.read_bytes()).digest() for p in files)

    snapshot = identity()
    start = perf_counter_ns()
    learning = kn.run(
        kn.KERN,
        "synth",
        "learn",
        DEV,
        "--budget",
        str(CAP),
        "--seed",
        "581",
        "--seeds",
        "3",
        "-o",
        out / "learn",
        timeout=240,
    )
    training_ns = perf_counter_ns() - start
    policy = out / "learn/policy.kn"
    frozen = policy.read_bytes()
    selected = read_policy(policy)
    print("frozen", selected, flush=True)
    rows = []
    totals = [[i, 0, 0, 0, 0, 0] for i in range(3)]
    for i, (name, (width, fn, expr)) in enumerate(tasks.items()):
        folder = out / name
        folder.mkdir()
        fixtures(folder, width, fn, expr)
        for seed in seeds:
            order = [0, 1, 2]
            Random(100000 * i + seed).shuffle(order)
            for method in order:
                kn.require(policy.read_bytes() == frozen, "policy changed")
                result = trial(folder, seed, method, policy, width, fn)
                rows.append((i, seed, method, *result))
                for j, k in enumerate((0, 1, 2, 6, 9), 1):
                    totals[method][j] += result[k]
        print(name, [sum(r[3] for r in rows if r[0] == i and r[2] == j) for j in range(3)], flush=True)
    kn.require(identity() == snapshot and policy.read_bytes() == frozen, "source drift")
    text = (
        lab.fingerprint("inputs", snapshot)
        + lab.fingerprint("frozen", frozen)
        + lab.fingerprint("learning", learning)
    )
    solved = all(
        totals[2][1] >= t[1] and (totals[2][2] < t[2] or totals[2][3] < t[3]) for t in totals[:2]
    )
    text += kn.record(
        "protocol",
        {
            "cap": CAP,
            "selected": selected,
            "tasks": len(tasks),
            "first_seed": seeds.start,
            "seeds": len(seeds),
            "training_ns": training_ns,
            "passed": int(solved),
        },
    )
    text += kn.table("totals", ("method", "proved", "attempts", "evaluated", "checks", "ns"), totals)
    text += kn.chunks(
        "trials",
        (
            "task",
            "seed",
            "method",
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
    print(totals, flush=True)
    kn.require(solved, "transfer gate missed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--fresh", action="store_true")
    args = parser.parse_args()
    validate(args.output.resolve(), args.fresh)
