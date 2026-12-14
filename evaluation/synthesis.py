"""Equal-attempt search controls. Run from the checkout with python3 -m evaluation.synthesis."""

import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
import subprocess
import tempfile

from synthesis import data as kn
from synthesis.cli import fingerprint

ROOT = Path(__file__).resolve().parents[1]
TASKS = {
    "distance": (2, lambda x, y: abs(x-y)),
    "positive_difference": (2, lambda x, y: max(0, x-y)),
    "square_plus_one": (1, lambda x: x*x+1),
    "affine": (1, lambda x: 3*x-2),
    "quadratic": (1, lambda x: x*x+3*x-2),
    "conditional": (3, lambda x, y, z: y if x>0 else z),
    "squared_distance": (2, lambda x, y: (x-y)**2),
    "multiply_add": (3, lambda x, y, z: x*y+z),
    "median": (3, lambda x, y, z: sorted((x, y, z))[1]),
}


def dataset(path, width, function, values):
    rows = []
    for inputs in product(values, repeat=width):
        rows.append((*inputs, function(*inputs)))
    path.write_text(kn.table("samples", [*(f"x{i}" for i in range(width)), "expected"], rows))


def one(path, seed, budget, control):
    name = "random" if control else "genetic"
    output = path / f"{name}-{seed}"
    command = [ROOT/"kern", "synth", "search", path/"train.kn", "--holdout", path/"test.kn",
               "--budget", str(budget), "--seed", str(seed), "-o", output]
    if control:
        command.append("--random")
    proc = subprocess.run(command, capture_output=True, timeout=120)
    if proc.returncode not in (0, 1) or not (output/"run.kn").exists():
        raise RuntimeError((command, proc.returncode, proc.stderr))
    report = kn.load(proc.stdout)
    result = kn.single(report, "result")
    counts = kn.single(report, "counters")
    if result["accepted"] != (proc.returncode == 0) or counts["attempts"] != budget:
        raise RuntimeError("inconsistent result")
    train = kn.single(report, "train")
    holdout = kn.single(report, "holdout")
    return (seed, control, result["accepted"], train["mismatches"], holdout["mismatches"],
            train["loss"], holdout["loss"], counts["attempts"], counts["evaluations"],
            counts["best_at"], len(report["kgp1"])-1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--seeds", type=int, default=12)
    parser.add_argument("--first-seed", type=int, default=101)
    parser.add_argument("--budget", type=int, default=10000)
    args = parser.parse_args()
    if (not 1 <= args.seeds <= 1000 or not 1 <= args.budget <= 10_000_000
            or not 1 <= args.first_seed <= 2**63-args.seeds):
        parser.error("invalid seeds or budget")
    data = fingerprint("suite", sha256(Path(__file__).read_bytes()).digest())
    data += fingerprint("engine", sha256((ROOT/"synthesis/engine.kn").read_bytes()).digest())
    data += fingerprint("compiler", sha256(kn.KERN.read_bytes()).digest())
    columns = ("seed", "random", "accepted", "train_misses", "test_misses", "train_loss",
               "test_loss", "attempts", "evaluations", "best_at", "tokens")
    with tempfile.TemporaryDirectory() as work:
        for name, (width, task) in TASKS.items():
            path = Path(work) / name
            path.mkdir()
            dataset(path/"train.kn", width, task, (-5, -2, 0, 1, 4))
            dataset(path/"test.kn", width, task, (-13, -1, 2, 7))
            counts = Counter()
            records = []
            for seed in range(args.first_seed, args.first_seed + args.seeds):
                for control in (seed % 2, 1-seed % 2):
                    result = one(path, seed, args.budget, control)
                    counts["random" if control else "genetic"] += result[2]
                    records.append(result)
            data += kn.chunks(name, columns, records)
            print(name, "genetic", counts["genetic"], "random", counts["random"], flush=True)
        source = Path(work)/"results.kn"
        source.write_text(data)
        kn.run(kn.KERN, "check", source, "--no-solver")
    with args.output.open("x") as f:
        f.write(data)


if __name__ == "__main__":
    main()
