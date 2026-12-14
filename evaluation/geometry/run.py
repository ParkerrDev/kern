"""Equal proposal caps, five paired seeds, a complete small grid and token counts."""
from pathlib import Path
import argparse
import subprocess

from synthesis import data as kn, lab

BASE = kn.KERN.parent
EX = BASE/"examples/synthesis/geometry"
CHECK = Path(__file__).with_name("verify_wing.py").resolve()
SEEDS = (17, 29, 41, 53, 65)
TASKS = ("wing", "body", "frame")


def trial(output, task, seed, method, budget):
    name = TASKS[task]
    folder = output / f"{name}-{seed}-{method}"
    source = EX/(name+".kn")
    flags = (["--confirm", CHECK], ["--goal", EX/"shell.kn"],
             ["--generator", EX/"ring.kn", "--goal", EX/"target.kn"])[task]
    raw = kn.run(kn.KERN, "synth", "shape", source, *flags, "--method", lab.METHODS[method],
                 "--seed", str(seed), "--budget", str(budget), "-o", folder, timeout=180)
    kn.require(raw == (folder/"run.kn").read_bytes(), "receipt disagreement")
    result = kn.load(raw)
    record = kn.single(result, "geometry")
    kn.require(kn.single(result, "verdict")["accepted"] == 1, "missing acceptance")
    points = [r for k, group in result.items() if k.startswith("trials") for r in group]
    best = min((r for r in points if r["ok"]), key=lambda r: (r["cost"], r["secondary"]))
    kn.require(record["proposed"] == best["id"] and len(points) == budget, "incorrect budget or rank")
    mesh = folder/"winner.obj"
    gen = ["--generator", EX/"ring.kn"] if task == 2 else []
    for label, path, index in (("replay", folder/"winner.kn", []),
                               ("indexed", source, ["--id", str(best["id"])])):
        obj = folder/(label+".obj")
        kn.run(kn.KERN, "synth", "mesh", path, *gen, *index, "-o", obj)
        kn.require(obj.read_bytes() == mesh.read_bytes(), "mesh digest drift")
        obj.unlink()
    if task == 0:
        high = kn.single(result, "lifting")["replay"]
        check = kn.single(result, "confirmation")["cost"]
        kn.require(abs(high-check) <= 20000, "lifting-line discretizations disagree")
    else:
        high = check = best["cost"]
    row = (task, seed, method, budget, record["unique"], record["feasible"], best["cost"],
           high, check, best["id"])
    print(name, lab.METHODS[method], seed, row[6:9], flush=True)
    return row


def counts(folder, tokenizer):
    code = """
from pathlib import Path
import sys, tiktoken
assert tiktoken.__version__ == '0.14.0'
enc = tiktoken.get_encoding('o200k_base')
for p in sys.argv[1:]:
    print(len(enc.encode_ordinary(Path(p).read_text())))
"""
    goal = ["", "shell.kn", "target.kn"]
    for i, name in enumerate(TASKS):
        run = folder / (name+("-17-1" if i < 2 else "-1-0"))
        files = [run/"winner.kn", run/"winner.obj", run/"input.kn"]
        if goal[i]:
            files.append(EX/goal[i])
        if i == 2:
            files.append(EX/"ring.kn")
        recipe, obj, *problem = map(int, kn.run(tokenizer, "-c", code, *files).split())
        yield (i, recipe, obj, sum(problem), recipe + (problem[-1] if i == 2 else 0))


def run(folder, tokenizer):
    folder.mkdir()
    rows = []
    for i, seed in enumerate(SEEDS):
        for method in ((1, 2) if i % 2 == 0 else (2, 1)):
            for task in (0, 1):
                rows.append(trial(folder, task, seed, method, 512))
    rows.append(trial(folder, 2, 1, 0, 121))
    text = kn.table("trials", ("task", "seed", "method", "visits", "unique", "feasible",
                               "cost", "fine", "external", "winner"), rows)
    text += kn.table("tokens", ("task", "recipe", "obj", "brief", "with_generator"),
                     counts(folder, tokenizer))
    text += lab.fingerprint("campaign", Path(__file__).read_bytes()+CHECK.read_bytes())
    for i, file in enumerate(sorted(folder.glob("*/run.kn"))):
        text += lab.fingerprint(f"run{i}", file.read_bytes())
    path = folder/"results.kn"
    path.write_text(text)
    kn.run(kn.KERN, "check", path, "--no-solver")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, default=BASE/".venv/bin/python")
    args = parser.parse_args()
    run(args.o.resolve(), args.tokenizer)
