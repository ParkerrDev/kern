"""Time source-to-module builds of the demo pixel function on Linux."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import re
import shutil
import subprocess
import tempfile
import time

from bench import measure
from build import OUT, SRC, isolate, run


def sources(folder):
    # Extract only the shader and its dependencies from each tested suite.
    # No unmeasured sibling functions go into a timed compile.
    c = (SRC / "kernels.c").read_text()
    rust = Path("bench/rust/src/lib.rs").read_text()
    zig = (SRC / "kernels.zig").read_text()
    ts = (SRC / "kernels.ts").read_text()
    files = {
        "shader.kn": Path("docs/web/ripples.kn").read_text(),
        "shader.c": c[:c.index("word clamp(")] + c[c.index("static word limit("):],
        "shader.rs": rust[:rust.index("#[must_use]")] + rust[rust.index("// Coordinates"):],
        "shader.zig": zig[zig.index("fn limit("):],
        "shader.ts": ts[ts.index("@inline function limit("):],
    }
    for name, text in files.items():
        (folder / name).write_text(text)


def rust_export(obj):
    symbols = run("llvm-nm", "--defined-only", "--extern-only", obj)
    names = re.findall(r" T (_RNvC\w+_6shader7ripples(?:B\w+)?)$", symbols, flags=re.M)
    if len(names) != 1:
        raise ValueError("Cannot identify the Rust shader export")
    return names[0]


def recipes(work):
    clang = ["--target=wasm32", "-ffreestanding", "-O3", "-c",
             work / "shader.c", "-o", "{obj}"]
    link = ["wasm-ld", "--no-entry", "--strip-all", "--export=ripples", "{obj}", "-o", "{wasm}"]
    rust = ["rustc", "--crate-type=lib", "--emit=obj", "--target=wasm32-unknown-unknown",
            "-Copt-level=3", "-Ccodegen-units=1", "-Cpanic=abort", "-Clink-dead-code",
            "-Csymbol-mangling-version=v0", work / "shader.rs", "-o"]
    # Resolve the export once as setup, outside all timed builds.
    run(*rust, work / "probe.o")
    symbol = rust_export(work / "probe.o")
    jobs = {
        "Kern": ("main", [["./kern", "build", work / "shader.kn", "--target", "wasm32", "-o", "{wasm}"]]),
        "C": ("ripples", [["clang", "-x", "c", *clang], link]),
        "C++": ("ripples", [["clang++", "-x", "c++", *clang], link]),
        "Rust": (symbol, [[*rust, "{obj}"], ["wasm-ld", "--no-entry", "--strip-all",
                          "--export=" + symbol, "{obj}", "-o", "{wasm}"]]),
    }
    if shutil.which("zig"):
        jobs["Zig"] = ("ripples", [
            ["zig", "build-obj", work / "shader.zig", "-target", "wasm32-freestanding",
             "-O", "ReleaseFast", "-fllvm", "--cache-dir", "{cache}", "--global-cache-dir",
             "{global_cache}", "-femit-bin={obj}"],
            link,
        ])
    if shutil.which("asc"):
        jobs["AssemblyScript"] = ("ripples", [
            ["asc", work / "shader.ts", "--optimize", "--runtime", "stub", "--noAssert", "-o", "{wasm}"]
        ])
    return jobs


def execute(commands, folder):
    wasm = folder / "shader.wasm"
    jobs = [[str(s).format(wasm=wasm, obj=folder / "shader.o", cache=folder / "zig-cache",
                          global_cache=folder.parent / "zig-global") for s in cmd] for cmd in commands]
    peak = 0
    cpu = 0
    start = time.perf_counter_ns()
    for command in jobs:
        with subprocess.Popen(command, stdout=subprocess.DEVNULL) as proc:
            _, status, usage = os.wait4(proc.pid, 0)
            proc.returncode = os.waitstatus_to_exitcode(status)
            if proc.returncode:
                raise subprocess.CalledProcessError(proc.returncode, command)
        peak = max(peak, usage.ru_maxrss)
        cpu += usage.ru_utime + usage.ru_stime
    ns = time.perf_counter_ns() - start
    return wasm, dict(ns=ns, cpu_us=round(cpu * 1e6), maxrss_kib=peak)


def study(work, rounds, startup=False):
    sources(work)
    jobs = recipes(work)
    required = ["clang", "clang++", "rustc", "llvm-nm", "wasm-ld", "node", "wasm2wat", "wat2wasm"]
    versions = {tool: run(tool, "--version").splitlines()[0] for tool in required}
    versions["z3"] = run(".venv/bin/z3", "--version")
    if "Zig" in jobs:
        versions["zig"] = run("zig", "version")
    if "AssemblyScript" in jobs:
        versions["asc"] = run("asc", "--version")
    data = dict(machine=platform.machine(), system=platform.system(), versions=versions,
                missing=[n for n in ("Zig","AssemblyScript") if n not in jobs],
                rounds=rounds, seed=1797, order=[], samples={})
    choices = {}
    for name, (export, commands) in jobs.items():
        folder = work / name
        folder.mkdir()
        wasm, _ = execute(commands, folder)
        run("wasm-validate", wasm)
        spec = isolate(wasm, export, 5, folder / "check.wasm")
        choices[name] = spec
        code = wasm.read_bytes()
        data["samples"][name] = dict(bytes=len(code), gzip=len(gzip.compress(code, compresslevel=9, mtime=0)),
                                     sha256=hashlib.sha256(code).hexdigest(), leaf=spec["sha256"], runs=[])
    # Compare every original module and a normalized driver to a separate oracle.
    measure("node", dict(tasks=dict(ripples=choices), rounds=1, passes=1))
    data["mode"] = "startup" if startup else "build"
    rng = random.Random(data["seed"])
    for index in range(rounds):
        order = list(jobs)
        rng.shuffle(order)
        data["order"].append(order)
        for name in order:
            if startup:
                code = work / name / "shader.wasm"
                observation = run("node", SRC / "startup.cjs", code, jobs[name][0])
                data["samples"][name]["runs"].append(json.loads(observation))
                continue
            folder = work / f"{index}-{name}"
            folder.mkdir()
            wasm, costs = execute(jobs[name][1], folder)
            sample = data["samples"][name]
            if hashlib.sha256(wasm.read_bytes()).hexdigest() != sample["sha256"]:
                raise ValueError(f"{name} round {index} differs from its verified artifact")
            sample["runs"].append(costs)
            shutil.rmtree(folder)
    return data


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--output", type=Path)
    cli.add_argument("--startup", action="store_true", help="measure a first pixel in fresh Node processes")
    cli.add_argument("--rounds", type=int, default=15)
    args = cli.parse_args()
    if platform.system() != "Linux" or args.rounds < 1:
        cli.error("Use Linux and a positive number of rounds")
    OUT.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        result = study(Path(tmp), args.rounds, args.startup)
    output = args.output or OUT / ("startup.json" if args.startup else "cost.json")
    output.write_text(json.dumps(result, indent=2) + "\n")
    print("Verified", len(result["samples"]) * args.rounds, result["mode"], "samples")
