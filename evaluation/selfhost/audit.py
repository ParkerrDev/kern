"""Check the archived claims against all retained policy and timing trials."""
import argparse
from hashlib import sha256
import struct
from collections import defaultdict
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from synthesis import data as kn
from evaluation.selfhost import engine

HERE = Path(__file__).resolve().parent


def audit_policies(summary, data):
    costs = kn.single(data, "costs")
    for split, n, tasks, seeds in (("training", 15, 6, range(401, 409)),
                                   ("held", 3, 8, range(901, 925))):
        rows = [r for key in data if key == split or key.startswith(split+"_") for r in data[key]
                if isinstance(r, dict)]
        keys = {(r["policy"], r["task"], r["seed"]) for r in rows}
        kn.require(len(keys) == len(rows) and keys == {
            (i, t, s) for i in range(n) for t in range(tasks) for s in seeds
        }, "missing or duplicate policy trial")
        totals, effort = defaultdict(int), defaultdict(int)
        for row in rows:
            k = row["policy"]
            kn.require(row["scored"]+row["skipped"] == costs["budget"]
                       and 1 <= row["best"] <= costs["budget"], "budget mismatch")
            kn.require(row["solved"] == int(row["loss"] == row["misses"] == 0), "false success")
            totals[k, row["task"]] += row["solved"]
            effort[k] += row["best"] if row["solved"] else costs["budget"]
        if split == "training":
            winner = min(range(n), key=lambda k: (-sum(totals[k, t] for t in range(tasks)), effort[k]))
            kn.require(winner == costs["selected"], "wrong training selection")
            attempts = costs["train_attempts"]
        else:
            expected = [(t, *(totals[i, t] for i in range(n))) for t in range(tasks)]
            kn.require([tuple(r.values()) for r in summary["policies"]] == expected, "wrong held totals")
            attempts = costs["test_attempts"]
        kn.require(len(rows)*costs["budget"] == attempts, "missing discovery cost")


def audit_timings(summary, data):
    choices = kn.single(data, "sizes")
    kn.require(choices == kn.single(summary, "engines"), "engine settings changed")
    for i in sorted(set(choices.values())-{0}):
        for metric in ("runtime", "compile"):
            name = metric+str(i)
            samples = [tuple(row.values()) for row in data[name]]
            keys = {(v, b) for v, b, *_ in samples}
            kn.require(len(samples) == 80 and keys == {(v, b) for v in (0, i) for b in range(40)},
                       "incomplete timing series")
            for b in range(40):
                kn.require({r[2] for r in samples if r[1] == b} == {0, 1}, "unpaired timing")
            kn.require(all(r[3] > 0 for r in samples), "invalid clock")
            expected = [engine.summary(samples, v) for v in (0, i)]+engine.interval(samples, i)
            expected += [int(median(r[5] for r in samples if r[0] == v)) for v in (0, i)]
            kn.require(list(kn.single(summary, name).values()) == expected, "incorrect timing summary")


def certificates(path):
    examples = HERE.parents[1]/"examples/synthesis"
    for job in ("bytes", "tokens", "solve", "refine"):
        result = kn.load((path/job/"run.kn").read_bytes())
        source = path/job/"winner.kn"
        spec = examples/("design/abs.spec.kn" if job == "refine" else "distance.spec.kn")
        for label, file in (("winner", source), ("spec", spec)):
            actual = struct.unpack(">8I", sha256(file.read_bytes()).digest())
            kn.require(actual == result[label+"_sha256"], "certificate inputs changed")
        kn.run(kn.KERN, "check", source, "--spec", spec, "--order")
    kn.run(kn.KERN, "check", path/"solve/winner.kn", "--laws", path/"laws/laws.kn", "--strict")
    stages = kn.load((path/"bootstrap/results.kn").read_bytes())
    kn.require(stages["stage1_sha256"] == stages["stage2_sha256"], "unstable bootstrap")


def audit(path):
    certificates(path)
    source = (path/"summary.kn").read_bytes()
    summary = kn.load(source)
    audit_policies(summary, kn.load((path/"tuning/results.kn").read_bytes()))
    audit_timings(summary, kn.load((path/"specialization/results.kn").read_bytes()))
    for i, label in enumerate(("bytes", "tokens"), 1):
        data = kn.load((path/label/"run.kn").read_bytes())
        chosen = kn.single(data, "decision")["winner"]
        kn.require(data["trials"][1]["error"] == 34, "accepted mutant")
        for j, key in ((0, 0), (i, chosen)):
            score, = [r for r in data["scores"] if r["id"] == key]
            kn.require(all(score[k] == summary["distance"][j][k] for k in ("x86", "arm", "tokens")),
                       "wrong deployment score")
    with TemporaryDirectory() as tmp:
        program = Path(tmp)/"audit.kn"
        program.write_bytes(source+b"\n"+(HERE/"audit.kn").read_bytes())
        exe = Path(tmp)/"audit"
        kn.run(kn.KERN, "build", program, "--order", "-o", exe)
        print("Additional exact held-out results", int(kn.run(exe)))
        # Replacing the winning measurements with a regression must fail the laws.
        row = summary["distance"][2]
        target = kn.words(row.values()).encode()
        row["tokens"] = summary["distance"][0]["tokens"]+1
        program.write_bytes(program.read_bytes().replace(target, kn.words(row.values()).encode(), 1))
        try:
            kn.run(kn.KERN, "check", program)
        except ValueError as error:
            kn.require("E34" in str(error), "unexpected mutation diagnostic")
        else:
            raise ValueError("negative control passed or has gone stale")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, nargs="?", default=HERE/"evidence")
    audit(parser.parse_args().path)
