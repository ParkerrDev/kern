"""Train a sampling policy on fixed tasks, then evaluate a frozen policy on new functions."""
import argparse
from itertools import product
from pathlib import Path
import struct
import tempfile
from time import monotonic_ns

from evaluation.synthesis import TASKS
from synthesis import data as kn, lab, policy
from synthesis.encoding import Program
from tests.synthesis import scalar

SOURCE = lab.HERE/"engine.kn"
BUDGET = 1500
TRAIN = ("distance", "affine", "conditional", "multiply_add", "median", "quadratic")
HELD = {
    "absolute_sum": (2, lambda x, y: abs(x+y)),
    "clipped_difference": (2, lambda x, y: min(0, y-x)),
    "square_sum": (2, lambda x, y: (x+y)**2),
    "range": (3, lambda x, y, z: max(x, y, z)-min(x, y, z)),
    "minimum_product": (3, lambda x, y, z: min(x*y, z)),
    "signed_sum": (2, lambda x, y: (x+y > 0)-(x+y < 0)),
    "maximum_difference": (3, lambda x, y, z: max(x-y, z)),
    "sum_of_squares": (2, lambda x, y: x*x+y*y),
}
BASE = (4, 8, 4, 6, 0)
OPTIONS = [BASE] + [(*p, w) for w in (0, 1, 2) for p in (
    (2, 16, 8, 3), (3, 32, 6, 4), (8, 4, 3, 8), (5, 16, 4, 2), (4, 8, 4, 6))
                   if (*p, w) != BASE]


def rows(task, values):
    width, f = task
    return [(*args, f(*args)) for args in product(values, repeat=width)]


def packet(data, budget, seed, mode=0):
    values = [len(data[0])-1, len(data), 12, budget, mode, 0, seed,
              *(1000000+n for row in data for n in row), 0, 0]
    return struct.pack(f"<{len(values)}Q", *values)


def trial(exe, task, seed, mode):
    train = rows(task, (-5, -2, 0, 1, 4))
    test = rows(task, (-13, -1, 2, 7))
    raw = kn.run(exe, data=packet(train, BUDGET, seed, mode))
    header, *cells = raw.splitlines()
    attempts, scored, skipped, _, _, _, _, at, slot, _ = map(int, header.split())
    kn.require(attempts == scored+skipped == BUDGET, "unequal budget")
    winner, = [line for line in cells if int(line.split()[0]) == slot]
    _, loss, *tokens = map(int, winner.split())
    Program(task[0], tuple(tokens))
    actual = sum(abs(scalar(tokens, args[:-1])-args[-1]) for args in train)
    kn.require(actual == loss, "independent loss mismatch")
    misses = sum(scalar(tokens, r[:-1]) != r[-1] for r in test)
    return int(not loss and not misses), loss, misses, at, scored, skipped


def build(work, settings):
    path = work/"engine.kn"
    path.write_text(policy.schedule(SOURCE.read_text(), settings))
    exe = work/"engine"
    kn.run(kn.KERN, "build", path, "--io", "--opt", "-o", exe)
    return exe


def select(out, totals):
    # The outer decision is itself a finite Kern objective. No test tasks enter this table.
    path = out/"training.kn"
    path.write_text(kn.table("training", ["id", "solved", "effort"], totals)+"""
fn count() = len(training)
fn feasible(i) = int(0<=i<count())
fn cost(i) = if 0<=i<count() { 1000-training_solved[i] } else { 1000 }
fn secondary(i) = if 0<=i<count() { training_effort[i] } else { 0 }
""")
    data = kn.run(kn.KERN, "synth", "design", path, "-o", out/"selection")
    selected = kn.single(kn.load(data), "design")["winner"]
    kn.require(selected == min(totals, key=lambda r: (-r[1], r[2]))[0], "selection disagreement")
    settings = OPTIONS[selected]
    path = out/"policy.kn"
    path.write_text(kn.vector("policy", (0, *settings)))
    return selected, path.read_bytes()


def evaluate(out):
    start = monotonic_ns()
    digest = lab.fingerprint("suite", Path(__file__).read_bytes())
    for name, path in (("compiler", kn.KERN), ("engine", SOURCE), ("schedule", lab.HERE/"policy.py"),
                       ("training", Path(__file__).parents[1]/"synthesis.py")):
        digest += lab.fingerprint(name, path.read_bytes())
    totals, trials = [], []
    columns = ("policy", "task", "seed", "solved", "loss", "misses", "best", "scored", "skipped")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for i, settings in enumerate(OPTIONS):
            exe = build(work, settings)
            solved = effort = 0
            for j, name in enumerate(TRAIN):
                for seed in range(401, 409):
                    result = trial(exe, TASKS[name], seed, 0)
                    trials.append((i, j, seed, *result))
                    solved += result[0]
                    effort += result[3] if result[0] else BUDGET
            totals.append((i, solved, effort))
            print("train", i, solved, effort, flush=True)
        selected, frozen = select(out, totals)
        print("frozen", selected, frozen, flush=True)
        elapsed = monotonic_ns()-start
        test = []
        for i, settings in enumerate((BASE, OPTIONS[selected], BASE)):
            exe = build(work, settings)
            for j, task in enumerate(HELD.values()):
                for seed in range(901, 925):
                    result = trial(exe, task, seed, int(i == 2))
                    test.append((i, j, seed, *result))
            print("test", i, sum(row[3] for row in test if row[0] == i), flush=True)
        kn.require(frozen == (out/"policy.kn").read_bytes(), "policy changed")
    data = digest+lab.fingerprint("frozen", frozen)
    data += kn.record("costs", dict(budget=BUDGET, policies=len(OPTIONS), selected=selected,
                      train_attempts=len(trials)*BUDGET, test_attempts=len(test)*BUDGET,
                      training_ns=elapsed, total_ns=monotonic_ns()-start))
    data += kn.chunks("training", columns, trials)+kn.chunks("held", columns, test)
    (out/"results.kn").write_text(data)
    kn.run(kn.KERN, "check", out/"results.kn", "--no-solver")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    args.output.mkdir()
    evaluate(args.output)
