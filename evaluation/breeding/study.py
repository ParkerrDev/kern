"""A fixed development tournament followed by a single transfer evaluation."""

import argparse
import subprocess
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random

from evaluation.synthesis import TASKS
from synthesis import cli
from synthesis import data as kn
from synthesis.encoding import Program
from synthesis.instrument import ENGINE, build, packet, timed

from .profile import FIELDS, STEPS, analyze

HERE = Path(__file__).resolve().parent

DEVELOP = ("distance", "square_plus_one", "affine", "conditional", "median", "positive_difference")
# The third field is an independent specification on the entire bounded domain.
TRANSFER = {
    "squared_distance": (*TASKS["squared_distance"], "min((x-y)*(x-y),1000000)"),
    "multiply_add": (*TASKS["multiply_add"], "clamp(x*y+z,-1000000,1000000)"),
    "quadratic": (*TASKS["quadratic"], "clamp(x*x+3*x-2,-1000000,1000000)"),
    "negative_gate": (3, lambda x, y, z: y if x < 0 else z, "if x<0 { y } else { z }"),
    "span": (
        3,
        lambda x, y, z: max(x, y, z) - min(x, y, z),
        "min(max(max(x,y),z)-min(min(x,y),z),1000000)",
    ),
    "sum_abs": (2, lambda x, y: abs(x) + abs(y), "min(max(x,-x)+max(y,-y),1000000)"),
}
BUDGET = 10000
TRAIN = (-5, -2, 0, 1, 4)
TEST = (-13, -1, 2, 7)
DEV_SEEDS = range(101, 113)
TEST_SEEDS = range(2001, 2033)
KEY = ("task", "seed", "policy")


def rows(width, fn, values):
    return [(*args, fn(*args)) for args in product(values, repeat=width)]


def save(path, data):
    with path.open("x") as f:
        f.write(data)
    kn.run(kn.KERN, "check", path, "--no-solver")


def choose(out, records):
    scores = []
    for p in range(8):
        hits = [first for _, _, policy, first, *_ in records if policy == p]
        kn.require(len(hits) == len(DEVELOP) * len(DEV_SEEDS), "missing trial")
        scores.append((p, sum(bool(h) for h in hits), sum(h or BUDGET + 1 for h in hits)))
    text = kn.record("protocol", {"budget": BUDGET, "trials": len(hits)})
    text += kn.table("policies", ("policy", "fits", "spent"), scores)
    path = out / "choose.kn"
    path.write_text(text + (HERE / "choose.kn").read_text())
    kn.run(kn.KERN, "build", path, "-o", out / "choose")
    winner = int(kn.run(out / "choose"))
    kn.require(winner == min(scores, key=lambda s: (-s[1], s[2], s[0]))[0], "ranking disagreement")
    print(text, "selected", winner, flush=True)
    return winner


def verify(folder, name, program, train, test):
    # Run the actual compiled candidate, even when training failed.
    tag = sha256(program.binary()).hexdigest()
    path = folder / (tag + ".kn")
    exe = folder / tag
    path.write_text(program.source())
    kn.require(Program.parse(path.read_text()) == program, "round trip")
    kn.run(kn.KERN, "build", path, "-o", exe)
    errors = [abs(int(kn.run(exe, *map(str, r[:-1]))) - r[-1]) for r in train + test]
    misses = sum(e != 0 for e in errors[len(train) :])
    train_loss = sum(errors[: len(train)])
    proof = -1
    if not (train_loss or misses):
        try:
            result = subprocess.run(
                [kn.KERN, "--json", "check", path, "--spec", folder / "spec.kn", "--order"],
                check=False,
                capture_output=True,
                timeout=5,
            )
            proof = 1 if result.returncode == 0 else 0 if b'"E34"' in result.stderr else -2
            (folder / (tag + ".log")).write_bytes(result.stderr)
        except subprocess.TimeoutExpired:
            proof = -3
    return train_loss, misses, proof


def run_task(out, engines, name, task_id, seeds, policies, final):
    folder = out / name
    folder.mkdir()
    width, fn = TRANSFER[name][:2] if final else TASKS[name]
    train = rows(width, fn, TRAIN)
    test = rows(width, fn, TEST) if final else []
    names = [*"xyz"[:width], "expected"]
    save(folder / "train.kn", kn.table("samples", names, train))
    if final:
        save(folder / "test.kn", kn.table("samples", names, test))
        guard = " && ".join(f"-1000000<={x}<=1000000" for x in names[:-1])
        (folder / "spec.kn").write_text(
            f"spec({','.join(names[:-1])}) = out == if {guard} {{ {TRANSFER[name][2]} }} else {{ 0 }}\n"
        )
    records, operators, progress = [], [], []
    checked = {}
    for seed in seeds:
        order = list(policies)
        Random(8192 * task_id + seed).shuffle(order)
        for p in order:
            plain, trace, cut = engines[p if p != 8 else 0]
            request = packet(train, seed, BUDGET, random=p == 8)
            variants = [plain, cut]
            if seed % 2:
                variants.reverse()
            runs = {exe: timed(exe, request) for exe in variants}
            stream, _ = timed(trace, request)
            archive, best, counts, ops, steps, first = analyze(stream, BUDGET, len(train), width)
            kn.require(archive == runs[plain][0] == runs[cut][0], "archive drift")
            loss = steps[-1][1]
            misses = proof = -1
            if final:
                if best not in checked:
                    checked[best] = verify(folder, name, best, train, test)
                actual, misses, proof = checked[best]
                kn.require(loss == actual, "native loss disagreement")
            key = (task_id, seed, p)
            records.append(
                (
                    *key,
                    first,
                    loss,
                    len(best.tokens),
                    misses,
                    proof,
                    runs[plain][1],
                    runs[cut][1],
                    *counts.values(),
                )
            )
            operators.extend((*key, i, *v) for i, v in enumerate(ops) if v[0])
            progress.extend((*key, *row) for row in steps)
            (folder / f"s{seed}p{p}.txt").write_bytes(archive)
    columns = (*KEY, "first_fit", "loss", "tokens", "test_misses", "proof", "ns", "cut_ns", *FIELDS)
    save(folder / "runs.kn", kn.chunks("runs", columns, records))
    for label, cols, values in [
        ("ops", (*KEY, "op", *FIELDS), operators),
        ("steps", (*KEY, *STEPS), progress),
    ]:
        save(folder / f"{label}.kn", kn.chunks(label, cols, values))
    print(name, len(records), "runs", flush=True)
    return records


def study(out):
    out.mkdir()
    work = out / "engines"
    work.mkdir()
    engines = {
        p: (build(work, p), build(work, p, trace=True), build(work, p, cut=True)) for p in range(8)
    }
    inputs = [
        kn.KERN,
        ENGINE,
        HERE.parent / "synthesis.py",
        *(
            ENGINE.parent / n
            for n in ("instrument.py", "telemetry.py", "variation.kn", "trace.kn", "cut.kn")
        ),
        *sorted(HERE.glob("*.py")),
        *sorted(HERE.glob("*.kn")),
        *sorted(work.glob("*.kn")),
    ]
    hashes = [sha256(path.read_bytes()).digest() for path in inputs]
    save(
        out / "inputs.kn",
        "".join(
            f"# {path.name}\n" + cli.fingerprint(f"input{i}", h)
            for i, (path, h) in enumerate(zip(inputs, hashes))
        ),
    )
    dev = []
    for i, name in enumerate(DEVELOP):
        dev.extend(run_task(out, engines, name, i, DEV_SEEDS, range(8), False))
    selected = choose(out, dev)
    save(out / "frozen.kn", kn.vector("selected", [selected]))
    for i, name in enumerate(TRANSFER, len(DEVELOP)):
        run_task(out, engines, name, i, TEST_SEEDS, sorted({0, selected, 8}), True)
    kn.require(hashes == [sha256(path.read_bytes()).digest() for path in inputs], "source drift")
    save(out / "complete.kn", kn.record("completed", {"development": len(dev), "selected": selected}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", type=Path, required=True)
    study(parser.parse_args().output.resolve())
