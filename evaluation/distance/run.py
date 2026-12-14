"""Linux process benchmark. Run with the repository venv, from the root."""
import argparse
import json
import os
import platform
import random
import statistics
import subprocess
import time
from pathlib import Path

import tiktoken

from .inputs import OUT, SRC, FILES, digest, expected, fetch

FIXTURES = ("input.txt", "levenshtein-words.txt")
ROUNDS = 3
SEED = 2131806149724795153


def commands():
    # source files counted, build command (if any), run command, version probe
    rustc = subprocess.check_output(["rustup", "which", "rustc"], text=True).strip()
    dep = max(Path("bench/rust/target/release/deps").glob("libanyhow-*.rlib"),
              key=lambda p: p.stat().st_mtime)
    rust = "bench/rust/src/bin/distance.rs"
    zig = next(Path(".venv/lib").glob("python*/site-packages/ziglang/zig"))
    for key, name, paths, args, version in [
        ("kern", "Kern", ["distance.kn"], ["./kern", "build", "@", "--io"], None),
        ("c", "C", ["distance.c", "row.h", "pairs.h"], ["clang", "-O3", "-s", "@"], None),
        ("objc", "ObjC", ["distance.m", "row.h", "pairs.h"], ["clang", "-O3", "-s", "@", "-lobjc"], None),
        ("asm", "ASM x86-64", ["driver.c", "pairs.h", "distance.s"],
         ["clang", "-O3", "-s", "@", str(SRC / "distance.s")], None),
        ("rust", "Rust", [rust], [rustc, "-O", "--edition=2024", "-Cstrip=symbols",
                                "--extern", f"anyhow={dep}", "@"], None),
        ("swift", "Swift", ["distance.swift"], ["swiftc", "-O", "@", "-Xlinker", "-s"], None),
        ("go", "Go", ["distance.go"], ["go", "build", "-ldflags=-s -w", "-o", "$", "@"], ["go", "version"]),
        ("zig", "Zig", ["distance.zig"], [str(zig), "build-exe", "@", "-lc", "-OReleaseFast",
                                        "-fstrip", "-femit-bin=$"], [str(zig), "version"]),
        ("bunexe", "Bun Compiled", ["distance.js"], ["bun", "build", "@", "--compile", "--outfile", "$"], None),
        ("clever", "CleverLang", [str(OUT / "race.clvr")], ["clever", "c", "@", "--exe"], None),
        ("mk", "Mk SIMD", [str(OUT / "mk.mk")], ["mk", "build", "--release", "-o", "$", "@"], ["mk", "version"]),
        ("scalar", "Mk scalar", [str(OUT / "scalar.mk")], ["mk", "build", "--release", "-o", "$", "@"], ["mk", "version"]),
    ]:
        files = [Path(p) if "/" in p else SRC / p for p in paths]
        dest = str(OUT / ("bin-" + key))
        if not any("$" in arg for arg in args):
            args += ["-o", "$"]
        build = [arg.replace("@", str(files[0])).replace("$", dest) for arg in args]
        yield key, name, files, build, [dest], version or [build[0], "--version"]

    for key, name, ext, args in [
        ("node", "Node", "js", ["node"]), ("deno", "Deno", "js", ["deno", "run"]),
        ("bun", "Bun", "js", ["bun"]), ("ruby", "Ruby", "rb", ["ruby"]),
        ("python", "Python", "py", ["python3"]),
        ("php", "PHP", "php", ["php", "-n", "-d", "opcache.enable_cli=0"]),
        ("jit", "PHP JIT", "php", ["php", "-n", "-d", "opcache.enable_cli=1",
                                  "-d", "opcache.jit=tracing", "-d", "opcache.jit_buffer_size=64M"]),
    ]:
        path = SRC / ("distance." + ext)
        yield key, name, [path], [], [*args, str(path)], [args[0], "--version"]


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cc", "-O2", "-Wall", "-Werror", SRC / "measure.c", "-o", OUT / "measure"], check=True)
    (OUT / "race.clvr").write_text(fetch("gist.clvr").split("\n", 1)[1] + (SRC / "main.clvr").read_text())
    for key, func in [("mk", "Distances"), ("scalar", "ScalarDistances")]:
        driver = (SRC / "main.mk").read_text().replace("try Distances(", "try " + func + "(")
        (OUT / (key + ".mk")).write_text(fetch("mk.txt") + driver)


def run_case(command, words, answer):
    result = subprocess.run([OUT / "measure", *command, *words], capture_output=True,
                            timeout=180, check=True)
    if result.stdout != answer:
        raise ValueError(f"{command}: wrong distances, got {digest(result.stdout)}")
    wall, cpu, rss = result.stderr.decode().split()
    return dict(ms=float(wall), cpu=float(cpu), rss=int(rss))


def build_case(cmd, output):
    Path(output).unlink(missing_ok=True)
    start = time.perf_counter_ns()
    # Python's timed wait can poll in 100 ms increments on Linux.
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    return (time.perf_counter_ns() - start) / 1e6


def collect(keys, smoke, cpu):
    prepare()
    enc = tiktoken.get_encoding("o200k_base")
    cases = {key: spec for key, *spec in commands() if not keys or key in keys}
    if set(keys) - cases.keys():
        raise ValueError("Unknown entry")
    data = {}
    checks = ["kitten", "sitting", "", "a", "a", "bb", "cab", "a" * 127, "b" * 128,
              "xy" * 87, "y" * 750]
    known = expected(checks)
    rounds = 1 if smoke else ROUNDS
    for key, (name, files, build, run, probe) in cases.items():
        print(name, flush=True)
        if key == "jit":
            subprocess.run([*run[:-1], "-r", 'exit(opcache_get_status(false)["jit"]["on"] ? 0 : 1);'], check=True)
        version = (digest(Path("./kern").read_bytes()) if key == "kern" else
                   subprocess.check_output(probe, text=True, stderr=subprocess.STDOUT).splitlines()[0])
        if build and not smoke:
            build_case(build, run[0])
        builds = [build_case(build, run[0]) for _ in range(rounds)] if build else []
        run_case(run, checks, known)
        data[key] = dict(name=name, version=version, source={str(p): digest(p.read_bytes()) for p in files},
                         tokens=sum(len(enc.encode(p.read_text())) for p in files),
                         binary=digest(Path(run[0]).read_bytes()) if build else None,
                         bytes=Path(run[0]).stat().st_size if build else None, build=builds,
                         samples={f: [] for f in FIXTURES})
    if smoke:
        return
    rng = random.Random(SEED)
    fixtures = {}
    answers = {}
    for file in FIXTURES:
        words = fetch(file).split()
        answer = expected(words)
        answers[file] = words, answer
        fixtures[file] = dict(words=len(words), pairs=answer.count(b"\n"), total=sum(map(int, answer.split())),
                              sha256=FILES[file][1], output=digest(answer))
    os.sched_setaffinity(0, {cpu})
    for _ in range(rounds):
        order = [(key, f) for key in cases for f in FIXTURES]
        rng.shuffle(order)
        for key, file in order:
            sample = run_case(cases[key][3], *answers[file])
            data[key]["samples"][file].append(sample)
            print(key, file, sample, flush=True)
    model = next(s.split(": ")[1] for s in Path("/proc/cpuinfo").read_text().splitlines()
                 if s.startswith("model name"))
    report = dict(model=model, system=platform.release(), cpu=cpu, rounds=rounds,
                  fixtures=fixtures, cases=data)
    path = OUT / "trial.json" if keys else Path("bench/distance.json")
    path.write_text(json.dumps(report, indent=2) + "\n")
    for item in data.values():
        print(item["name"], *(round(statistics.median(s["ms"] for s in seq), 2)
                              for seq in item["samples"].values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    parser.add_argument("keys", nargs="*")
    args = parser.parse_args()
    collect(args.keys, args.smoke, args.cpu)
