"""Build independent packed frame loops and time checked resident RGBA output."""
import argparse
import base64
import json
import os
from pathlib import Path
import re
from statistics import median
import sys

from bench import measure
from build import OUT, SRC, run
from counter_memory import identity
from events import ENGINES, ROUNDS, SDK, link
from footprint import instructions
from rows import bodies

HERE = OUT / "pixels"
BASE = "69a8f35"
PREVIOUS = SRC / "history" / BASE / "ripples-simd.wat"
KERN = SDK / "ripples.kn"
RUST = Path("bench/rust/examples/pixels.rs")
PEERS = ("C", "C++", "Rust", "Zig", "AssemblyScript")
NAMES = ("Kern SIMD", "Kern scalar", BASE, *PEERS)
LABELS = [*NAMES, "Kern copy"]
WIDTH, HEIGHT, PASSES, LONG = 960, 400, 24, 120


def fingerprints():
    paths = [KERN, RUST, PREVIOUS, SRC / "bench.py", SRC / "build.py", SRC / "events.py",
             SRC / "footprint.py", SRC / "rows.py"]
    paths += [SRC / f"pixels.{ext}" for ext in ("py", "js", "c", "ts", "zig")]
    return {str(p): identity(p.read_bytes())["sha256"] for p in paths}


def peers():
    for name, tool, mode in (("C", "clang", "c"), ("C++", "clang++", "c++")):
        for flag, ext in (("-S", "s"), ("-c", "o")):
            run(tool, "-x", mode, "--target=wasm32", "-ffreestanding", "-O3", "-msimd128", flag,
                SRC / "pixels.c", "-o", HERE / f"{name}.{ext}")
        link(HERE, name, ["frame"])
    run("zig", "build-obj", SRC / "pixels.zig", "-target", "wasm32-freestanding", "-O", "ReleaseFast",
        "-mcpu=baseline+simd128", "-fllvm", f"-femit-bin={HERE}/Zig.o", f"-femit-asm={HERE}/Zig.s")
    link(HERE, "Zig", ["frame"])
    run("asc", SRC / "pixels.ts", "--enable", "simd", "--optimize", "--noAssert", "--runtime", "stub",
        "-o", HERE / "AssemblyScript.wasm")
    run("rustc", "--edition=2024", "--crate-type=lib", f"--emit=obj={HERE}/Rust.o,asm={HERE}/Rust.s",
        "--target=wasm32-unknown-unknown", "-Copt-level=3", "-Ccodegen-units=1", "-Cpanic=abort",
        "-Ctarget-feature=+simd128", "-Csymbol-mangling-version=v0", RUST)
    symbols = run("llvm-nm", "--defined-only", "--extern-only", HERE / "Rust.o")
    rust, = re.findall(r" T (_RNvC\w+_6pixels5frame(?:B\w+)?)$", symbols, re.M)
    link(HERE, "Rust", [rust])
    return rust


def build():
    HERE.mkdir(exist_ok=True, parents=True)
    versions = {tool: run(tool, "--version").splitlines()[0] for tool in
                ("clang", "clang++", "rustc", "wasm-ld", "wasm2wat", "asc", "node")}
    versions["zig"] = run("zig", "version")
    rust = peers()
    run("wat2wasm", PREVIOUS, "-o", HERE / f"{BASE}.wasm")
    for name, args in (("Kern scalar", ()), ("Kern SIMD", ("--simd",))):
        run("./kern", "build", KERN, "--target", "wasm32", "--batch", *args, "-o", HERE / f"{name}.wasm")
    modules, files = {}, {}
    for name in NAMES:
        path = HERE / f"{name}.wasm"
        run("wasm-validate", path)
        wat = run("wasm2wat", path)
        path.with_suffix(".wat").write_text(wat + "\n")
        path.with_suffix(".dis").write_text(run("wasm-objdump", "-d", path) + "\n")
        functions = bodies(wat)
        if (name == "Kern SIMD" or name in PEERS) != any("i32x4.mul" in f for f in functions):
            raise ValueError(f"Review packed frame loop in {name}")
        data = path.read_bytes()
        modules[name] = dict(**identity(data), functions=len(functions),
                             optimized=instructions(path, len(functions), True),
                             no_inlining=instructions(path, len(functions), False))
        files[name] = base64.b64encode(data).decode()
    files["Kern copy"] = files["Kern SIMD"]
    return modules, versions, dict(files=files, labels=LABELS, rust=rust, peers=PEERS, rounds=ROUNDS,
                                   width=WIDTH, height=HEIGHT, passes=PASSES)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--cpu", type=int)
    cli.add_argument("--reverse", action="store_true")
    cli.add_argument("--build", action="store_true")
    cli.add_argument("--long", action="store_true", help="time five times as many frames per block")
    args = cli.parse_args()
    modules, versions, inputs = build()
    if args.build:
        return
    if args.cpu not in os.sched_getaffinity(0):
        cli.error("Supply an available --cpu")
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    side = "reverse" if args.reverse else "forward"
    if args.long:
        inputs["passes"] = LONG
        side = "long-" + side
    path = HERE / f"{side}.json"
    inputs["reverse"] = args.reverse
    log = path.with_suffix(".host.json")
    results = {}
    with Capture(log, exclude=[args.cpu]) as session:
        os.sched_setaffinity(0, [args.cpu])
        with session.trial("web", "pixels", int(args.reverse)):
            for name in (ENGINES[::-1] if args.reverse else ENGINES):
                results[name] = measure(name, inputs, "pixels.js")
                samples = results[name]["samples"]
                print(name, {k: round(median(v) / inputs["passes"], 3) for k, v in samples.items()}, flush=True)
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    conditions.update(observer=host["observer"]["affinity"], profile=host["initial"]["profile"],
                      ac=host["initial"]["ac"])
    data = dict(modules=modules, versions=versions, reverse=args.reverse, affinity=[args.cpu],
                conditions=conditions, sources=fingerprints(), engines=results)
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
