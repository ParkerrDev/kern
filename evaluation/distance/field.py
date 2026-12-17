"""Time the oriented implementations alongside the full CLI field on one core."""

import argparse
from datetime import datetime, timezone
import json
import os
import platform
import random
import subprocess
from pathlib import Path

from . import control
from .inputs import FILES, OUT, SRC, digest, expected, fetch
from .run import FIXTURES, ROUNDS, SEED, commands, prepare, run_case


def programs():
    oriented = json.loads(Path("bench/distance-oriented.json").read_bytes())["images"]
    replacements = {"kern": "kern", "c": "cWord", "rust": "rustWord"}
    for key, name, files, build, run, probe in commands():
        if key in replacements:
            image = oriented[replacements[key]]
            files = list(map(Path, image["source"]))
            build = [
                str(files[0]) if s == str(SRC / "distance.c") or s.endswith("/distance.rs") else s
                for s in build
            ]
            if key == "kern":
                build = ["./kern", "build", str(files[0]), "--io", "--opt", "-o", run[0]]
        yield key, name, files, build, run, probe
    pomar = str(OUT / "bin-pomar")
    source = SRC / "oriented.pmr"
    yield ("pomar", "Pomarlang", [source],
           ["pomar", "build", str(source), "--release", "--cc=clang", "-o", pomar],
           [pomar], ["pomar", "--version"])
    kova = OUT / "bin-kova"
    source = SRC / "oriented.kova"
    yield ("kova", "Kova", [source],
           ["kova", "build", "--release", "--out-dir=" + str(kova), str(source)],
           [str(kova / "oriented")], ["kova", "--version"])
    cpp = str(OUT / "bin-cpp")
    source = SRC / "oriented.c"
    yield (
        "cpp",
        "C++",
        [source],
        ["clang++", "-std=c++20", "-x", "c++", "-O3", "-s", str(source), "-o", cpp],
        [cpp],
        ["clang++", "--version"],
    )


def collect(cpu, revision):
    started = datetime.now(timezone.utc).isoformat()
    prepare()
    cases = {}
    for key, name, files, build, run, probe in programs():
        print(name, flush=True)
        if build:
            build = [arg.replace("build/race/bin-", "build/race/field-") for arg in build]
            run = [run[0].replace("build/race/bin-", "build/race/field-")]
            subprocess.run(build, check=True, stdout=subprocess.DEVNULL)
        if key == "jit":
            subprocess.run(
                [*run[:-1], "-r", 'exit(opcache_get_status(false)["jit"]["on"] ? 0 : 1);'], check=True
            )
        version = (
            digest(Path("kern").read_bytes())
            if key == "kern"
            else subprocess.check_output(probe, text=True, stderr=subprocess.STDOUT).splitlines()[0]
        )
        if key == "pomar":
            version += " / " + subprocess.check_output(["clang", "--version"], text=True).splitlines()[0]
        if key == "rust":
            build[0] = "rustc"
        cases[key] = {
            "name": name,
            "version": version,
            "source": {str(p): digest(p.read_bytes()) for p in files},
            "binary": digest(Path(run[0]).read_bytes()) if build else None,
            "build": build,
            "run": run,
            "samples": {f: [] for f in FIXTURES},
        }
    fixtures, inputs = {}, {}
    for file in FIXTURES:
        words = fetch(file).split()
        answer = expected(words)
        inputs[file] = words, answer
        fixtures[file] = {
            "words": len(words),
            "pairs": answer.count(b"\n"),
            "output": digest(answer),
            "sha256": FILES[file][1],
        }
    os.sched_setaffinity(0, {cpu})
    rng = random.Random(SEED)
    for index in range(ROUNDS):
        order = [(k, f) for k in cases for f in FIXTURES]
        rng.shuffle(order)
        for key, file in order:
            entry = cases[key]
            sample = run_case(entry["run"], *inputs[file])
            entry["samples"][file].append(sample)
            print(index, key, file, sample["ms"], flush=True)
    model = next(
        s.split(": ")[1]
        for s in Path("/proc/cpuinfo").read_text().splitlines()
        if s.startswith("model name")
    )
    report = {
        "model": model,
        "revision": revision,
        "started": started,
        "finished": datetime.now(timezone.utc).isoformat(),
        "system": platform.release(),
        "cpu": cpu,
        "rounds": ROUNDS,
        "seed": SEED,
        "fixtures": fixtures,
        "cases": cases,
    }
    Path("bench/distance-field.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int, default=4)
    cli.add_argument("--revision", help="Compiler revision for a source archive without Git")
    args = cli.parse_args()
    revision = args.revision or subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    collect(args.cpu, revision)
    control.collect()
