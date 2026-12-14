"""Paired follow-up on the numbered Rust file query. Uses the 24-row study's inputs."""
import argparse
import json
import os
from pathlib import Path
import random
from statistics import median
import subprocess
import tempfile

from evaluation.cli import measure, paths, scorecard

PREVIOUS = "d58a380f01cdaf95fd1e0ba6371df8e68c798146"
ROUNDS = 30
NAMES = ("SlopLang", "Blood", "Previous")


def collect(folder, compiler, previous):
    if len(os.sched_getaffinity(0)) != 2:
        raise ValueError("pin the runner to exactly two CPUs")
    cohort = json.loads(scorecard.FILES.read_bytes())
    reference = json.loads(Path("bench/cli.json").read_bytes())
    before = folder / "previous.kn"
    source = Path("utilities/lfind.kn")
    if previous:
        before.write_bytes(previous.read_bytes())
    else:
        before.write_bytes(subprocess.check_output(["git", "show", PREVIOUS + ":" + str(source)]))
    tools = {"bfd": measure.TOOLS["bfd"], "previous": folder / "previous",
             "lfind": folder / "lfind", "measure": folder / "measure"}
    digest = paths.search.digest
    if digest(before) != cohort["sources"]["lfind"]:
        raise ValueError("wrong previous source")
    inputs = [compiler, before, source, Path("evaluation/distance/measure.c")]
    pinned = {p: digest(p) for p in inputs}
    for path, name in ((source, "lfind"), (before, "previous")):
        subprocess.run([compiler, "build", path, "--io", "--workers", "--opt", "-o", tools[name]], check=True)
    subprocess.run(["cc", "-O2", inputs[-1], "-o", tools["measure"]], check=True)
    pinned.update({p: digest(p) for p in tools.values()})
    for name, key in (("bfd", "bfd"), ("previous", "lfind"), ("measure", "measure")):
        if pinned[tools[name]] != cohort["binaries"][key][0]:
            raise ValueError("changed replay binary: " + name)
    box = ["bwrap", *paths.search.SANDBOX, "--setenv", "HOME", "/", "--setenv", "PATH", "/usr/bin",
           "--ro-bind", str(paths.search.WORK / "big"), "/fixture/big", "--chdir", "/fixture"]
    for name, exe in tools.items():
        box += ["--ro-bind", str(exe), "/" + name]
    (_, kind, ours, peer, expected), = (job for job in paths.jobs(reference) if job[0] == "suffix")
    commands = {"SlopLang": paths.bounded(ours), "Blood": paths.bounded(peer),
                "Previous": ["/previous", *paths.bounded(ours)[1:]]}
    report = dict(acceptance="NOT_RUN", rounds=ROUNDS, warmup=paths.WARMUP, seed=measure.SEED,
                  columns=cohort["columns"], cpus=sorted(os.sched_getaffinity(0)), compiler=pinned[compiler],
                  sources={"lfind": pinned[source], "previous": pinned[before]},
                  binaries={k: [pinned[p], p.stat().st_size] for k, p in tools.items()},
                  commands=commands, sha256=expected, samples=[])
    rng = random.Random(measure.SEED)
    for block in range(-paths.WARMUP, ROUNDS):
        report["samples"].append({k: paths.sample(box + ["/measure"], "suffix", kind, k, commands[k], expected)
                                  for k in rng.sample(NAMES, len(NAMES))})
        print("Checked block", block, flush=True)
    if any(digest(p) != value for p, value in pinned.items()):
        raise ValueError("source or binary changed")
    return report


def summarize(study):
    scores = scorecard.checked(study["samples"], NAMES, ROUNDS)
    for k, values in scores.items():
        print(k, values)
    for peer in NAMES[1:]:
        for j, label in enumerate(study["columns"]):
            pairs = [(row["SlopLang"][j], row[peer][j]) for row in study["samples"][paths.WARMUP:]]
            print(peer, label, sum(a < b for a, b in pairs), "of", len(pairs), median(a/b for a, b in pairs))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--compiler", type=Path, default=Path("slop"))
    cli.add_argument("--previous", type=Path, help="use the pinned source without a local Git history")
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    if args.output.exists():
        raise SystemExit("choose a fresh output path")
    with tempfile.TemporaryDirectory(dir="build") as temp:
        data = collect(Path(temp), args.compiler.resolve(), args.previous)
    summarize(data)
    with args.output.open("x") as result:
        json.dump(data, result, separators=(",", ":"))
        result.write("\n")
