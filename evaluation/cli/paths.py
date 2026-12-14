"""Paired replay of all 14 search, traversal and disk rows in the local Blood comparison."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import tempfile

from evaluation.blood import published as search
from evaluation.builds.archive import recorded_input
from evaluation.cli import measure

ORDER = ("literal", "matching", "lines", "alternatives", "files", "paths", "jpg", "links")
BEFORE = "811b1d1fffb1d2e58a36b457f8a7fbbf9eaa92d08696abf8635d2ad12b2088f9"
TOOLS = ("bgrep", "bfd", "bdu")
WARMUP = 2
ROUNDS = 9


def jobs(reference):
    files = search.fixture_files()
    originals = [json.loads(line) for line in Path("bench/blood-lanes.jsonl").read_text().splitlines()]
    rows = [*search.grep_cases(files), *search.find_cases()]
    for key, (label, kind, sides), archive in zip(ORDER, rows, originals[1:-1], strict=True):
        if label != archive["case"] or not archive["matched"]:
            raise ValueError("changed search workload")
        expected = archive["sides"]["kern"]["output"][0]
        yield key, kind, sides["kern"], sides["blood"], expected
    for group, key, _, commands in measure.cases():
        if group in ("disk", "find", "search"):
            archive = reference["cases"][key]
            if archive["commands"] != commands or group != archive["group"]:
                raise ValueError(f"changed workload {key}")
            yield key, group, commands["Kern"], commands["Blood"], archive["sha256"]


def bounded(argv):
    exe, *args = argv
    if exe in ("/lgrep", "/lfind"):
        return [exe, "-j2", *args]
    if exe in ("/bfd", "/bgrep"):
        return [exe, "-j", "2", *args]
    return argv


def setup(folder, compiler, reference):
    tools = {name: measure.TOOLS[name] for name in TOOLS}
    sources = {"lfind": Path("utilities/lfind.kn"), "lgrep": Path("utilities/lgrep.kn"),
               "usage": Path("evaluation/cli/usage.kn")}
    previous = folder / "previous.kn"
    # The archive predates rejection of unreachable returns after fail().
    old = recorded_input("utilities/lfind.kn")
    stop = b'fail("lfind: unterminated byte class");'
    previous.write_bytes(old.replace(stop + b"\n    return 0;", stop, 1))
    if search.digest(previous) != BEFORE:
        raise ValueError("wrong serial size walker")
    sources["previous"] = previous
    tools["measure"] = folder / "measure"
    subprocess.run(["cc", "-O2", "evaluation/distance/measure.c", "-o", tools["measure"]], check=True)
    for name, path in sources.items():
        tools[name] = folder / name
        workers = [] if name == "usage" else ["--workers"]
        subprocess.run([compiler, "build", path, "--io", *workers, "--opt", "-o", tools[name]], check=True)
    pins = {name: reference["tools"][name] for name in TOOLS}
    pins["measure"] = reference["files"]["measure"]
    if any(search.digest(tools[k]) != v for k, v in pins.items()):
        raise ValueError("changed peer or timer")
    if search.digest(Path("/usr/bin/zstd")) != reference["system"]["zstd"]:
        raise ValueError("changed compressor")
    root = folder / "fixture"
    root.mkdir()
    shutil.copytree(search.WORK / "tree", root / "tree")
    (root / "big").mkdir()
    measure.compressed_fixtures(root)
    box = ["bwrap", *search.SANDBOX, "--setenv", "HOME", "/", "--setenv", "PATH", "/usr/bin",
           "--ro-bind", str(root), "/fixture", "--ro-bind", str(search.WORK / "big"), "/fixture/big",
           "--chdir", "/fixture"]
    for name, exe in tools.items():
        box += ["--ro-bind", str(exe), "/" + name]
    return box + ["/measure"], sources, tools


def sample(box, key, kind, name, cmd, expected):
    trial = subprocess.run([*box, *cmd], stdin=subprocess.DEVNULL, timeout=60, capture_output=True)
    if trial.returncode or not trial.stdout:
        raise ValueError((key, name, trial.returncode, trial.stderr[:160]))
    if kind in ("paths", "lines"):
        digest = search.normal(kind, trial.stdout)[0]
    else:
        value = measure.normalize(kind, key, trial.stdout, name, 0)
        digest = hashlib.sha256(value).hexdigest()
    if digest != expected:
        raise ValueError((key, name, "output mismatch", digest, expected))
    wall, cpu, rss = trial.stderr.split()
    return [float(wall), float(cpu), int(rss)]


def collect(folder, compiler, rounds):
    if len(os.sched_getaffinity(0)) != 2:
        raise ValueError("pin the runner to exactly two CPUs")
    reference = json.loads(Path("bench/cli.json").read_text())
    field = list(jobs(reference))
    box, sources, tools = setup(folder, compiler, reference)
    pinned = {p: search.digest(p) for p in (compiler, *sources.values(), *tools.values())}
    report = dict(acceptance="NOT_RUN", rounds=rounds, warmup=WARMUP, seed=measure.SEED,
                  columns=["wall_ms", "cpu_ms", "peak_kib"], cpus=sorted(os.sched_getaffinity(0)),
                  compiler=pinned[compiler], sources={k: pinned[p] for k, p in sources.items()},
                  binaries={k: [pinned[p], p.stat().st_size] for k, p in tools.items()}, cases={})
    rng = random.Random(measure.SEED)
    for block in range(-WARMUP, rounds):
        for key, kind, ours, peer, expected in rng.sample(field, len(field)):
            commands = {"SlopLang": bounded(ours), "Blood": bounded(peer)}
            if key == "empty":
                commands["Previous"] = ["/previous", *commands["SlopLang"][1:]]
            row = report["cases"].setdefault(key, dict(sha256=expected, samples=[]))
            row["samples"].append({k: sample(box, key, kind, k, commands[k], expected)
                                   for k in rng.sample(list(commands), len(commands))})
        print("Checked block", block, flush=True)
    if any(search.digest(p) != h for p, h in pinned.items()):
        raise ValueError("build inputs or tools changed")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=Path("slop"))
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("choose a fresh output path")
    with tempfile.TemporaryDirectory(dir="build") as temp:
        result = collect(Path(temp), args.compiler.resolve(), 0 if args.smoke else ROUNDS)
    with args.output.open("x") as out:
        json.dump(result, out, separators=(",", ":"))
        out.write("\n")
