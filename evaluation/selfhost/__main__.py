"""Replay the offline study in a fresh directory. No compiler or policy is installed."""
import argparse
from hashlib import sha256
from pathlib import Path
from statistics import median

from evaluation.selfhost import artifacts, bootstrap, engine, language, tune
from synthesis import data as kn, lab

ROOT = lab.HERE.parent
EX = ROOT/"examples/synthesis"


def read(path):
    return kn.load((path/"run.kn").read_bytes())


def experiments(out):
    def command(name, *argv):
        result = kn.run(kn.KERN, "synth", *argv, "-o", out/name, timeout=180)
        kn.require(result == (out/name/"run.kn").read_bytes(), "receipt mismatch")
        return read(out/name)

    absolute = EX/"design"
    feedback = command("refine", "refine", absolute/"abs.kn", "--spec", absolute/"abs.spec.kn",
                       "--policy", absolute/"tuned.kn", "--budget", "64")
    kn.require(feedback.get("refuted") and feedback["rounds"][-1]["error"] == 0,
               "missing proof feedback")
    common = ["--spec", EX/"distance.spec.kn", "--holdout", EX/"distance.test.kn"]
    command("search", "search", EX/"distance.train.kn", *common)
    baseline = out/"search/winner.kn"
    wrong = out/"mutant.kn"
    wrong.write_text("fn main(x,y)=min(x,y)\n")
    results = []
    for i, goal in enumerate(("bytes", "tokens")):
        run = command(goal, "improve", baseline, *common, "--proposal", wrong,
                      "--goal", goal, "--tokenizer", ROOT/".venv/bin/python")
        decision = kn.single(run, "decision")
        kn.require(decision["improved"] and run["trials"][1]["error"] == 34, "bad optimization")
        index = decision["winner"]
        if not i:
            results.append((0, *[run["scores"][0][c] for c in ("tokens", "x86", "arm")]))
        row, = [r for r in run["scores"] if r["id"] == index]
        kn.require(row["cost"] < run["scores"][0]["cost"], "no strict saving")
        results.append((i+1, row["tokens"], row["x86"], row["arm"]))
    command("benchmark", "benchmark", baseline, "--against", out/"bytes/winner.kn",
            "--spec", EX/"distance.spec.kn", "--cases", EX/"distance.train.kn", "--blocks", "40")
    command("solve", "solve", EX/"distance.spec.kn", "--holdout", EX/"distance.test.kn")
    command("laws", "laws", out/"solve/winner.kn")
    return kn.table("distance", ["variant", "tokens", "x86", "arm"], results)


def policies(out):
    path = out/"tuning"
    path.mkdir()
    tune.evaluate(path)
    data = kn.load((path/"results.kn").read_bytes())
    held = [row for name, block in data.items() if name.startswith("held") for row in block]
    results = []
    for i in range(len(tune.HELD)):
        keys = {(r["policy"], r["seed"]): r for r in held if r["task"] == i}
        kn.require(len(keys) == 72, "missing held-out trials")
        scores = [sum(keys[k, seed]["solved"] for seed in range(901, 925)) for k in range(3)]
        results.append((i, *scores))
    return kn.table("policies", ["task", "default", "tuned", "random"], results)


def timings(out):
    path = out/"specialization"
    engine.evaluate(path)
    data = kn.load((path/"results.kn").read_bytes())
    sizes = kn.single(data, "sizes")
    text = kn.record("engines", sizes)
    for i in sorted(set(sizes.values())-{0}):
        for metric in ("runtime", "compile"):
            name = metric+str(i)
            samples = data[name]
            row = kn.single(data, name+"_summary")
            for variant, label in [(0, "base"), (i, "new")]:
                values = [r["rss_kib"] for r in samples if r["variant"] == variant]
                kn.require(len(values) == 40, "incomplete timing block")
                row[label+"_kib"] = int(median(values))
            text += kn.record(name, row)
    return text


def identity():
    files = [kn.KERN, lab.CROSS, ROOT/"packaging/kern.lock", *lab.HERE.glob("*.py"),
             *lab.HERE.glob("*.kn"), *Path(__file__).parent.glob("*.py"),
             *Path(__file__).parent.glob("*.kn"), *EX.rglob("*.kn"), ROOT/"evaluation/synthesis.py",
             ROOT/"tests/synthesis.py", ROOT/"evaluation/observe/meter.c"]
    return b"".join(sha256(p.read_bytes()).digest() for p in sorted(files))


def study(out):
    out.mkdir()
    original = identity()
    summary = lab.fingerprint("inputs", original)
    bootstrap.bootstrap(out/"bootstrap")
    artifacts.evaluate(out/"artifacts")
    summary += experiments(out)
    language.measure(out/"language")
    summary += policies(out)
    summary += timings(out)
    kn.require(identity() == original, "study inputs changed during measurement")
    (out/"summary.kn").write_text(summary)
    kn.run(kn.KERN, "check", out/"summary.kn", "--no-solver")
    print(summary, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    study(parser.parse_args().output.resolve())
