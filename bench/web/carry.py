"""Time the same batch with a common Wasm loop and compiler-optimized source loops."""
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
from events import ENGINES, KERN, METHODS, RUST, link
from footprint import instructions
from normalize_report import read
import rows
from rows import COUNT, MODES, PEERS, WIDTHS

BASE = "206e386"
HERE = OUT / "carry"
EXTRA = tuple(f"{name} loop" for name in PEERS)
NAMES = (*rows.NAMES, BASE, *EXTRA)
COPIES = (*NAMES, "Kern B", "Old B")
LABELS = [f"{w} {m} {k}" for w in WIDTHS for m in MODES for k in COPIES]
EXTS = ("c", "zig", "ts", "rs")


def fingerprints():
    inputs = [SRC / f"carry.{ext}.in" for ext in EXTS] + [SRC / "carry.py"]
    return {**rows.fingerprints(), **{str(p): identity(p.read_bytes())["sha256"] for p in inputs}}


def native_loops(width, directory):
    # Feed precisely the scalar sources used for the control modules to
    # each compiler, with the contiguous loop in the same translation unit.
    original = [SRC / f"events.{ext}" for ext in EXTS[:-1]] + [RUST]
    for source, ext in zip(original, EXTS, strict=True):
        tail = (SRC / f"carry.{ext}.in").read_text()
        if width == "i32":
            source = WIDTHS[width][0] / source.name
            tail = tail.replace("i64", "i32")
        (directory / source.name).write_text(source.read_text().rstrip() + "\n\n" + tail)
    symbols = (*METHODS, "batch")
    for name, tool, lang in (("C", "clang", "c"), ("C++", "clang++", "c++")):
        flags = ("-x", lang, "--target=wasm32", "-mbulk-memory", "-ffreestanding", "-O3")
        for mode, ext in (("-S", "s"), ("-c", "o")):
            run(tool, *flags, mode, directory / "events.c", "-o", directory / f"{name} loop.{ext}")
        link(directory, name + " loop", symbols)
    run("zig", "build-obj", directory / "events.zig", "-target", "wasm32-freestanding",
        "-mcpu=baseline+bulk_memory", "-O", "ReleaseFast", "-fllvm",
        f"-femit-bin={directory}/Zig loop.o", f"-femit-asm={directory}/Zig loop.s")
    link(directory, "Zig loop", symbols)
    run("asc", directory / "events.ts", "--optimize", "--noAssert", "--runtime", "stub",
        "-o", directory / "AssemblyScript loop.wasm")
    run("rustc", "--edition=2024", "--crate-type=lib",
        f"--emit=obj={directory}/Rust loop.o,asm={directory}/Rust loop.s",
        "--target=wasm32-unknown-unknown", "-Copt-level=3", "-Ctarget-feature=+bulk-memory",
        "-Ccodegen-units=1", "-Cpanic=abort", "-Csymbol-mangling-version=v0",
        "--crate-name=rolling", directory / RUST.name)
    table = run("llvm-nm", "--defined-only", "--extern-only", directory / "Rust loop.o")
    rust = {}
    for name in symbols:
        rust[name], = re.findall(rf" T (_RNvC\w+_7rolling{len(name)}{name}(?:B\w+)?)$", table, re.M)
    link(directory, "Rust loop", rust.values())
    return rust


def build(previous):
    modules, versions, inputs = rows.build()
    inputs.update(labels=LABELS, sourceLoops=EXTRA, rust={})
    for width in WIDTHS:
        directory = HERE / width
        directory.mkdir(exist_ok=True, parents=True)
        inputs["rust"][width] = native_loops(width, directory)
        suffix = ":i32" if width == "i32" else ""
        flags = [arg for method in METHODS for arg in ("--export", method + suffix)]
        prior = directory / f"{BASE}.wasm"
        run(previous.resolve(), "build", KERN, "--target", "wasm32", "--io", "--batch", *flags, "-o", prior)
        record = read("rows-forward.json")["modules"][width]["Kern"]
        if identity(prior.read_bytes()) != {k: record[k] for k in ("bytes", "sha256")}:
            raise ValueError(f"Expected the compiler from {BASE}")
        for name in (BASE, *EXTRA):
            path = directory / (name + ".wasm")
            run("wasm-validate", path)
            wat = run("wasm2wat", path)
            if "(import " in wat:
                raise ValueError(f"Unexpected imports in {name}")
            path.with_suffix(".wat").write_text(wat + "\n")
            path.with_suffix(".dis").write_text(run("wasm-objdump", "-d", path) + "\n")
            count = len(rows.bodies(wat))
            data = path.read_bytes()
            modules[width][name] = dict(**identity(data), functions=count,
                                        optimized=instructions(path, count, True),
                                        no_inlining=instructions(path, count, False))
            inputs["files"][width][name] = base64.b64encode(data).decode()
    return modules, versions, inputs


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--previous", type=Path, required=True)
    cli.add_argument("--cpu", type=int)
    cli.add_argument("--reverse", action="store_true")
    cli.add_argument("--build", action="store_true")
    args = cli.parse_args()
    modules, versions, inputs = build(args.previous)
    if args.build:
        return
    if args.cpu not in os.sched_getaffinity(0):
        cli.error("Supply an available --cpu")
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    path = HERE / ("reverse.json" if args.reverse else "forward.json")
    inputs["reverse"] = args.reverse
    log = path.with_suffix(".host.json")
    results = {}
    with Capture(log, exclude=[args.cpu]) as session:
        os.sched_setaffinity(0, [args.cpu])
        with session.trial("web", "carry", int(args.reverse)):
            for name in (ENGINES[::-1] if args.reverse else ENGINES):
                results[name] = measure(name, inputs, "rows.js")
                samples = results[name]["samples"]
                print(name, {k: round(median(v), 3) for k, v in samples.items() if "prepared" in k}, flush=True)
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    conditions.update(observer=host["observer"]["affinity"], profile=host["initial"]["profile"],
                      ac=host["initial"]["ac"])
    data = dict(modules=modules, versions=versions, reverse=args.reverse, affinity=[args.cpu],
                conditions=conditions, sources=fingerprints(), engines=results)
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
