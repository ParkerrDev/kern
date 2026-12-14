"""Build rolling windows, retain their disassembly and measure per-event delivery."""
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
from count_matched import ENGINES
from counter_memory import identity
from footprint import instructions
from normalize import SDK, url

HERE = OUT / "events"
KERN = SDK / "rolling.kn"
RUST = Path("bench/rust/examples/rolling.rs")
METHODS = ("push", "recent", "reset")
OLD = "6934ee7"
BASELINE = SRC / "history" / OLD / "rolling.wat"
MODULES = ("Kern", "C", "C++", "Zig", "AssemblyScript", "Rust", "Kern memory", "Kern wrapper", OLD, "Chunks")
LABELS = (*MODULES[:-1], "JavaScript", "Kern SDK", "SDK a5f7827", "Chunks", "Batched")
ROUNDS = 11
COUNT = 1048576
OLD_SDK = SRC / "history/a5f7827/library.mjs"


def sources():
    paths = [SRC / f"events.{ext}" for ext in ("py", "js", "c", "zig", "ts")]
    paths += [KERN, BASELINE, RUST, OLD_SDK, SRC / "events-memory.wat", SRC / "events-wrapper.wat",
              SRC / "bench.py", SDK / "kern.mjs", SDK / "chunks.mjs", SDK / "library.mjs"]
    return {str(path): identity(path.read_bytes())["sha256"] for path in paths}


def link(name, symbols=METHODS):
    run("wasm-ld", "--no-entry", "--strip-all", "-z", "stack-size=16384",
        *("--export=" + s for s in symbols), HERE / f"{name}.o", "-o", HERE / f"{name}.wasm")


def compile_kern():
    flags = ("--target", "wasm32", "--io")
    exports = [arg for name in METHODS for arg in ("--export", name)]
    run("./kern", "build", KERN, *flags, *exports, "-o", HERE / "Kern.wasm")
    # Use exactly the same declarations and push body for the byte API.
    window, _ = KERN.read_text().split("  proc recent(")
    chunk = HERE / "chunks.kn"
    chunk.write_text(window.replace("task {", "task {\n  buf input[65536];") + """  proc chunk(n) {
    var i = 0;
    while i < n {
      let value = push(bitcast_i64(load64(input,i)));
      store64(input,i,bitcast_u64(value));
      i = i + 8;
    }
    write(1,input,0,n);
    return 0;
  }
  proc main() { return 0; }
}
""")
    run("./kern", "build", chunk, *flags, "--stream", "--chunks", "-o", HERE / "Chunks.wasm")


def build(native=False):
    HERE.mkdir(exist_ok=True, parents=True)
    compile_kern()
    run("wat2wasm", BASELINE, "-o", HERE / f"{OLD}.wasm")
    for control in ("memory", "wrapper"):
        run("wat2wasm", SRC / f"events-{control}.wat", "-o", HERE / f"Kern {control}.wasm")
    for name, tool, lang in (("C", "clang", "c"), ("C++", "clang++", "c++")):
        flags = ("-x", lang, "--target=wasm32", "-mbulk-memory", "-ffreestanding", "-O3")
        for mode, ext in (("-S", "s"), ("-c", "o")):
            run(tool, *flags, mode, SRC / "events.c", "-o", HERE / f"{name}.{ext}")
        link(name)
    run("zig", "build-obj", SRC / "events.zig", "-target", "wasm32-freestanding",
        "-mcpu=baseline+bulk_memory", "-O", "ReleaseFast", "-fllvm",
        f"-femit-bin={HERE}/Zig.o", f"-femit-asm={HERE}/Zig.s")
    link("Zig")
    run("asc", SRC / "events.ts", "--optimize", "--noAssert", "--runtime", "stub",
        "-o", HERE / "AssemblyScript.wasm")
    run("rustc", "--edition=2024", "--crate-type=lib", f"--emit=obj={HERE}/Rust.o,asm={HERE}/Rust.s",
        "--target=wasm32-unknown-unknown", "-Copt-level=3", "-Ctarget-feature=+bulk-memory",
        "-Ccodegen-units=1", "-Cpanic=abort", "-Csymbol-mangling-version=v0", "--crate-name=rolling", RUST)
    symbols = run("llvm-nm", "--defined-only", "--extern-only", HERE / "Rust.o")
    rust = {}
    for name in METHODS:
        rust[name], = re.findall(rf" T (_RNvC\w+_7rolling{len(name)}{name}(?:B\w+)?)$", symbols, re.M)
    link("Rust", rust.values())
    modules = {}
    for name in MODULES:
        path = HERE / f"{name}.wasm"
        run("wasm-validate", path)
        wat = run("wasm2wat", path)
        if "(import " in wat:
            raise ValueError(f"Unexpected imports in {name}")
        path.with_suffix(".wat").write_text(wat + "\n")
        path.with_suffix(".dis").write_text(run("wasm-objdump", "-d", path) + "\n")
        modules[name] = identity(path.read_bytes())
        if native:
            count = int(re.search(r"Function .+ count: (\d+)", run("wasm-objdump", "-h", path))[1])
            modules[name].update(functions=count, optimized=instructions(path, count, True),
                                 no_inlining=instructions(path, count, False))
    versions = {tool: run(tool, "--version").splitlines()[0] for tool in (
        "clang", "clang++", "llvm-nm", "rustc", "asc", "wasm-ld", "wasm2wat", "wat2wasm")}
    versions["zig"] = run("zig", "version")
    return modules, versions, rust


def sdk_url(file):
    code = file.read_text()
    return url(code.replace("'./kern.mjs'", "'" + url((SDK / "kern.mjs").read_bytes()) + "'").encode())


def run_suites(args, data, rust):
    data["affinity"] = sorted(os.sched_getaffinity(0))
    modules = {key: base64.b64encode((HERE / f"{key}.wasm").read_bytes()).decode() for key in MODULES}
    inputs = dict(modules=modules, library=sdk_url(SDK / "library.mjs"), chunks=sdk_url(SDK / "chunks.mjs"),
                  previous=sdk_url(OLD_SDK),
                  rust=rust, labels=LABELS, rounds=args.rounds, count=COUNT, reverse=args.reverse)
    for engine in (args.engines[::-1] if args.reverse else args.engines):
        result = measure(engine, inputs, "events.js")
        data["engines"][engine] = result
        print(engine, {k: round(median(v), 3) for k, v in result["samples"].items()}, flush=True)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--cpu", type=int)
    cli.add_argument("--build", action="store_true")
    cli.add_argument("--native", action="store_true")
    cli.add_argument("--reverse", action="store_true")
    cli.add_argument("--engines", nargs="+", choices=ENGINES, default=ENGINES)
    cli.add_argument("--rounds", type=int, default=ROUNDS, choices=range(1, 32))
    cli.add_argument("--output", type=Path)
    args = cli.parse_args()
    modules, versions, rust = build(args.native)
    if args.build:
        return
    path = args.output or HERE / ("reverse.json" if args.reverse else "forward.json")
    data = dict(modules=modules, versions=versions, sources=sources(), reverse=args.reverse, engines={})
    if args.cpu is None:
        run_suites(args, data, rust)
    else:
        sys.path.insert(0, str(Path.cwd()))
        from evaluation.observe import Capture
        from evaluation.observe.report import audit
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Select an available logical CPU")
        log = path.with_suffix(".host.json")
        with Capture(log, exclude=[args.cpu]) as session:
            os.sched_setaffinity(0, [args.cpu])
            with session.trial("web", "events", int(args.reverse)):
                run_suites(args, data, rust)
        host = audit(log)
        data["conditions"] = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
        data["conditions"].update(profile=host["initial"]["profile"], ac=host["initial"]["ac"],
                                  observer=host["observer"]["affinity"])
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
