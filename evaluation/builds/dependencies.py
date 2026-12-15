"""Same incremental protocol, two compiler revisions, ten paired edits."""
import argparse
import csv
from io import StringIO
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile

from evaluation.builds import incremental as study
from evaluation.builds.session import ENV
from evaluation.stats import require

ARCHIVE = Path("bench/dependencies.json")
PRIOR = "26b4c3bb34f51360ffc66ff38560a6b98b7685a4"
REVISION = "6d22436bf5be1ac4b8ba0dc0740cf2218342c15b"
SEED = 771043
VIEW = Path("rune/todo/view.kn")
LAWS = Path("rune/todo/interaction.laws.kn")
FLAGS = ["--strict", "--laws", "interaction.kn"]
TODO = {
    "row": ("Row count", "n+int(add)-int(remove)", "n-int(remove)+int(add)"),
    "progress": ("Progress bar", "312000*done/max(1,total)", "done*312000/max(total,1)"),
    "stale": ("Stale click", "key==current", "key>=current"),
}
CASES = {**study.CASES, **TODO}
ARTIFACTS = dict(study.ARTIFACTS,
    row="9b0aa3721a59165e44d3ffaa4474bae8b3655860e6db6463f64efc5cbb213067",
    progress="c32fb0b2ea25cb5f8cca4755cef70ca302793b471eebce22b6ee34b66ce8434f", stale="E35")
REUSED = {
    "baseline": dict(study.REUSED, row=0, progress=18),
    "candidate": dict(study.REUSED, owner=20, row=75, progress=90),
}
PINS = dict(
    baseline="9f09339a7112063ff08bd493222d34eb0f2793845b2f129558328da1cf12d338",
    candidate="558a15f9f7bd880e3157eeff3bb4cd5917ba1dacdb3faca5d95f5804356c4ba1",
    distance={k: v for k, v in study.PINS.items() if k != "compiler_image"},
    view="8531e95901219f08ede7363030d8ca02dc115861189dcdcfd46756fbcca191be",
    laws="8398df2bcef73f6880b8ef83d806b0154239ae15c215f6008ebd436feecba8ce",
    row="c83052c1c51a3ca90d99b3409ec1bf1774acbb6156952c9839c6c99b0038a814",
    progress="3e2334cffc70b52ff41de8857606b068adeb2846b14892b3f84d8842ea0d2316",
    stale="a218f896a989f0400732e89be6d8420bc57142272b3a221cffb63babe5b00886",
    flags=FLAGS)
# Operation, six arguments, expected integer. Exercise edits at the beginning,
# middle and end of the list, full capacity, invalid counts and stale keys.
PROBES = [
    (0, 0, 0, 0, 0, 0, 0, 1),
    (0, 3, 1, 3, 0, 3, 1, 2),
    (0, 3, 1, 3, 0, 4, 0, 3),
    (0, 65536, 0, 65536, 0, 131072, 0, -1),
    (5, 0, 0, 0, 0, 0, 0, 0),
    (5, 7, 3, 0, 0, 0, 0, 312000*3//7),
    (5, 65536, 65536, 0, 0, 0, 0, 312000),
    (5, 2, 3, 0, 0, 0, 0, -1),
    (19, 0, 8, 2, 8, 0, 0, 2),
    (19, 0, 8, 2, 7, 0, 0, -1),
]


def edited(key):
    _, old, new = TODO[key]
    src = VIEW.read_bytes()
    require(src.count(old.encode()) == 1, "ambiguous Todo edit")
    return src.replace(old.encode(), new.encode())


def fingerprint(tools):
    for mode, tool in tools.items():
        inputs = study.inputs(tool)
        require(inputs.pop("compiler_image") == PINS[mode] and inputs == PINS["distance"],
                "wrong compiler, solver or distance inputs")
    require(study.digest(VIEW.read_bytes()) == PINS["view"] and study.digest(LAWS.read_bytes()) == PINS["laws"]
            and all(study.digest(edited(k)) == PINS[k] for k in TODO), "wrong Todo inputs")
    return {name: study.digest(tool.read_bytes()) for name, tool in tools.items()}


def schedule():
    rng = random.Random(SEED)
    for n in range(study.WARMUP+study.ROUNDS):
        keys = list(CASES)
        rng.shuffle(keys)
        for key in keys:
            yield n, key, rng.choice(["candidate", "baseline"])


def todo(tool, work, key):
    (work/FLAGS[-1]).write_bytes(LAWS.read_bytes())
    _, out, reply, stderr, prime, elapsed = study.requests(
        tool, work, VIEW.read_bytes(), edited(key), FLAGS, 125, True)
    if key == "stale":
        error = json.loads(stderr)
        require((error["code"], error["line"], error["path"]) == ("E35", 39, FLAGS[-1])
                and out.read_bytes() == b"unpublished", "failed to reject stale clicks")
        artifact = "E35"
    else:
        require(not stderr, "unexpected Todo diagnostic")
        for *args, expected_value in PROBES:
            result = subprocess.run([out, *map(str, args)], cwd=work, env=ENV,
                                    check=True, capture_output=True, timeout=5)
            require(not result.stderr and result.stdout == f"{expected_value}\n".encode(), "Todo mismatch")
        artifact = study.digest(out.read_bytes())
    return dict(reply=reply, artifact=artifact, prime_ns=prime, edit_ns=elapsed)


def expected(key, mode):
    if key in ("wrong", "stale"):
        return dict(status=1, proof="rejected", queries=0)
    count = 125 if key in TODO else study.expected(key, True)["queries"]
    reused = REUSED[mode][key]
    proof = "miss" if not reused else "hit" if reused == count else "partial"
    return dict(status=0, proof=proof, queries=count, reused=reused)


def validate(key, mode, trial):
    require(trial["artifact"] == ARTIFACTS[key] and trial["reply"] == expected(key, mode),
            f"wrong result or reuse for {mode} {key}")
    for field in ("prime_ns", "edit_ns"):
        require(type(trial[field]) is int and trial[field]>0, "missing elapsed time")


def compute(data):
    require(data["prior"] == PRIOR and data["revision"] == REVISION and data["pins"] == PINS
            and data["acceptance"] == "NOT_RUN" and data["seed"] == SEED
            and data["warmup"] == study.WARMUP and data["rounds"] == study.ROUNDS,
            "changed proof dependency experiment")
    return study.paired(data, CASES, schedule(), validate)


def export():
    data = json.loads(ARCHIVE.read_bytes())
    stats = compute(data)
    require(stats == data["intervals"], "incorrect dependency intervals")
    rows = {"recheck": [], "total": []}
    out = StringIO()
    sheet = csv.writer(out, lineterminator="\n")
    sheet.writerow(["change", "phase", "rounds", "prior_ms", "current_ms", "paired_ratio",
                    "simultaneous95_low", "simultaneous95_high", "queries", "prior_reused",
                    "current_reused", "outcome"])
    for key, (label, _, _) in CASES.items():
        before, after = (expected(key, mode) for mode in ("baseline", "candidate"))
        for phase in ("edit", "pair"):
            cell = stats["cells"][f"{key}/{phase}"]
            times = [cell[mode]["median"] for mode in ("baseline", "candidate")]
            rows["recheck" if phase == "edit" else "total"].append([label, *[round(t, 3) for t in times]])
            sheet.writerow([key, phase, study.ROUNDS, *times, cell["ratio"], *cell["simultaneous95"],
                            after["queries"] or "", before.get("reused", ""), after.get("reused", ""),
                            after["proof"]])
    return rows, out.getvalue()


def collect(tools, dest):
    cpus = sorted(os.sched_getaffinity(0))
    require(len(cpus) == 1 and not dest.exists(), "pin to one CPU and choose a new path")
    data = dict(prior=PRIOR, revision=REVISION, pins=PINS, acceptance="NOT_RUN", seed=SEED,
                warmup=study.WARMUP, rounds=study.ROUNDS, cpu=cpus[0], nice=os.nice(0),
                compilers=fingerprint(tools), samples=[])
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        work = Path(tmp).resolve()
        for n, key, first in schedule():
            sample = dict(block=n, case=key, first=first)
            for mode in (first, "candidate" if first == "baseline" else "baseline"):
                tool = tools[mode]
                sample[mode] = todo(tool, work, key) if key in TODO else study.invocation(tool, work, key, True)
                validate(key, mode, sample[mode])
            data["samples"].append(sample)
            if len(data["samples"]) % len(CASES) == 0:
                print("Checked block", n+1, flush=True)
    require(fingerprint(tools) == data["compilers"], "inputs changed")
    data["intervals"] = compute(data)
    with dest.open("x") as out:
        print(json.dumps(data, separators=(",", ":")), file=out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prior", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    collect(dict(baseline=args.prior.resolve(), candidate=args.current.resolve()), args.output)
