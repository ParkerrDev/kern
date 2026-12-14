"""Randomized warm builds for exactly the 15 programs in the u64 run."""
import argparse
import json
import os
from pathlib import Path
import platform
import random
import re
import subprocess

from evaluation.stats import positive, require
from evaluation.stats.timings import ratios
from .inputs import OUT, digest, expected, fetch
from .paired import FIXTURES, ROUNDS, WARMUP, WORD_VARIANTS, image_specs

SEED = 159023
RUNTIME = Path("bench/distance-words.json")
BUILDS = Path("bench/distance-word-builds.json")
DEST = OUT / "word-builds"
KERN = ("kern", "rowKern")


def schedule():
    rng = random.Random(SEED)
    for block in range(-WARMUP, ROUNDS):
        yield block, rng.sample(WORD_VARIANTS, len(WORD_VARIANTS))


def check_specs(report, runtime, runtime_path):
    require(report["scored"] is False and report["cache"] == "warm", "scope changed")
    require((report["seed"], report["warmup"], report["rounds"]) == (SEED, WARMUP, ROUNDS),
            "different build plan")
    require(report["runtime"] == digest(runtime_path.read_bytes()), "different runtime report")
    for field in ("launcher", "model", "system", "fixtures"):
        require(report[field] == runtime[field], f"mismatched {field}")
    require(tuple(report["specs"]) == WORD_VARIANTS, "different builds")
    for key, spec in report["specs"].items():
        prev = runtime["images"][key]
        path = str(DEST / key)
        command = [arg.replace(prev["path"], path) for arg in prev["command"]]
        require(spec["command"] == command and spec["path"] == path, f"flags changed for {key}")
        require(spec["source"] == prev["source"], f"source changed for {key}")
        if key in KERN:
            # The compiler's AArch64 template table was reordered. The
            # emitted x86 executables must still match on every rebuild.
            require(re.fullmatch("[0-9a-f]{64}", spec["version"]) and
                    spec["version"] == report["specs"]["kern"]["version"], "compiler ID")
        else:
            require(spec["version"] == prev["version"], f"compiler changed for {key}")


def analyze(report, runtime_path=RUNTIME):
    runtime = json.loads(runtime_path.read_bytes())
    check_specs(report, runtime, runtime_path)
    replies = {f: runtime["fixtures"][f]["output"] for f in FIXTURES}
    cells = {k: [] for k in WORD_VARIANTS[1:]}
    for (index, order), block in zip(schedule(), report["blocks"], strict=True):
        trials = block["trials"]
        require((index, order) == (block["block"], list(trials)), "different build schedule")
        for key, row in trials.items():
            require(row["output"] == replies, f"incorrect result for {key}")
            require(re.fullmatch("[0-9a-f]{64}", row["binary"]), "invalid binary digest")
            if key in KERN:
                require(row["binary"] == runtime["images"][key]["binary"], f"changed {key} image")
            for field in ("ms", "cpu", "rss", "bytes"):
                positive(row[field])
        if index >= 0:
            for key, records in cells.items():
                first = "candidate" if order.index("kern") < order.index(key) else "baseline"
                records.append(dict(block=str(index), first=first, candidate=trials["kern"]["ms"],
                                    baseline=trials[key]["ms"], candidate_ok=True, baseline_ok=True))
    return ratios(cells, tuple(cells), core=False)


def rebuild(spec, fixtures):
    exe = Path(spec["path"])
    exe.unlink(missing_ok=True)
    # Time only the compiler and its descendants. The check and hashes
    # below run outside this launcher's fork-through-exit clock.
    proc = subprocess.run([OUT / "measure", *spec["command"]], capture_output=True, timeout=300)
    if proc.returncode:
        raise ValueError(f"{exe}: build failed: {proc.stderr[-1000:]!r}")
    wall, cpu, rss = proc.stderr.splitlines()[-1].split()
    binary = digest(exe.read_bytes())
    outputs = {}
    for name, (words, answer) in fixtures.items():
        result = subprocess.run([exe, *words], capture_output=True, timeout=60, check=True)
        require(result.stdout == answer and not result.stderr, f"{exe} failed {name}")
        outputs[name] = digest(result.stdout)
    require(binary == digest(exe.read_bytes()), "image changed during validation")
    return dict(binary=binary, bytes=exe.stat().st_size, ms=float(wall), cpu=float(cpu),
                rss=int(rss), output=outputs)


def collect(runtime_path):
    from .paired import analyze as runtime_intervals
    runtime = json.loads(runtime_path.read_bytes())
    require(runtime_intervals(runtime, words=True) == runtime["wall_ms"], "invalid runtime report")
    specs = image_specs(DEST, True)
    model = next(s.split(": ")[1] for s in Path("/proc/cpuinfo").read_text().splitlines()
                 if s.startswith("model name"))
    report = dict(scored=False, cache="warm", seed=SEED, warmup=WARMUP, rounds=ROUNDS,
                  runtime=digest(runtime_path.read_bytes()), launcher=digest((OUT/"measure").read_bytes()),
                  model=model, system=platform.release(), affinity=sorted(os.sched_getaffinity(0)),
                  specs=specs, fixtures=runtime["fixtures"], blocks=[])
    check_specs(report, runtime, runtime_path)
    fixtures = {}
    for name in FIXTURES:
        words = fetch(name).split()
        answer = expected(words)
        require(digest(answer) == runtime["fixtures"][name]["output"], "oracle changed")
        fixtures[name] = words, answer
    for index, order in schedule():
        trials = {}
        for key in order:
            trials[key] = rebuild(specs[key], fixtures)
        report["blocks"].append(dict(block=index, trials=trials))
        print(index, round(sum(row["ms"] for row in trials.values())), "ms building", flush=True)
    require(specs == image_specs(DEST, True), "build inputs changed")
    report["wall_ms"] = analyze(report, runtime_path)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=RUNTIME)
    parser.add_argument("--out", type=Path, default=Path("build/distance-word-builds.json"))
    args = parser.parse_args()
    args.out.write_text(json.dumps(collect(args.runtime), indent=2, allow_nan=False) + "\n")
