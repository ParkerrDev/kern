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
NUMBERS = OUT / "numbers"
NUMBER_MODULES = (*MODULES[:6], "Kern i64", "Identity")
NUMBER_LABELS = (*NUMBER_MODULES[:6], "JavaScript", "Kern SDK", "Convert", "Convert SDK",
                 "BigInt", "Identity i32", "Identity i64",
                 *("Fixed " + key for key in (*NUMBER_MODULES[:6], "JavaScript", "BigInt", "Identity i32", "Identity i64")))
ROUNDS = 11
COUNT = 1048576
OLD_SDK = SRC / "history/a5f7827/library.mjs"


def sources(numbers=False):
    paths = [SRC / f"events.{ext}" for ext in ("py", "js", "c", "zig", "ts")]
    paths += [KERN, BASELINE, RUST, OLD_SDK, SRC / "events-memory.wat", SRC / "events-wrapper.wat",
              SRC / "bench.py", SDK / "kern.mjs", SDK / "chunks.mjs", SDK / "library.mjs"]
    if numbers:
        paths.append(SRC / "numbers.js")
    return {str(path): identity(path.read_bytes())["sha256"] for path in paths}


def link(directory, name, symbols=METHODS):
    run("wasm-ld", "--no-entry", "--strip-all", "-z", "stack-size=16384",
        *("--export=" + s for s in symbols), directory / f"{name}.o", "-o", directory / f"{name}.wasm")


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


def full_width():
    compile_kern()
    run("wat2wasm", BASELINE, "-o", HERE / f"{OLD}.wasm")
    for control in ("memory", "wrapper"):
        run("wat2wasm", SRC / f"events-{control}.wat", "-o", HERE / f"Kern {control}.wasm")


def number_sources():
    # The maximum total is 64 * 65535, so all peers can use i32 storage
    # and arithmetic as well as the same signed input and output types.
    result = []
    for source in (SRC / "events.c", SRC / "events.zig", SRC / "events.ts", RUST):
        text = source.read_text().replace("long long word", "int word").replace("i64", "i32")
        if source.suffix == ".ts":
            text = text.replace("512, 8", "256, 4").replace("* 8", "* 4").replace("0, 512", "0, 256")
        path = NUMBERS / source.name
        path.write_text(text)
        result.append(path)
    for suffix, key in ((":i32", "Kern"), ("", "Kern i64")):
        exports = [arg for name in METHODS for arg in ("--export", name + suffix)]
        run("./kern", "build", KERN, "--target", "wasm32", "--io", *exports, "-o", NUMBERS / f"{key}.wasm")
    control = NUMBERS / "identity.wat"
    control.write_text('(module (func (export "id32") (param i32) (result i32) local.get 0) '
                       '(func (export "id64") (param i64) (result i64) local.get 0))\n')
    run("wat2wasm", control, "-o", NUMBERS / "Identity.wasm")
    return result


def build(native=False, numbers=False):
    directory = NUMBERS if numbers else HERE
    directory.mkdir(exist_ok=True, parents=True)
    if numbers:
        c, zig, ts, rs = number_sources()
    else:
        full_width()
        c, zig, ts, rs = SRC / "events.c", SRC / "events.zig", SRC / "events.ts", RUST
    for name, tool, lang in (("C", "clang", "c"), ("C++", "clang++", "c++")):
        flags = ("-x", lang, "--target=wasm32", "-mbulk-memory", "-ffreestanding", "-O3")
        for mode, ext in (("-S", "s"), ("-c", "o")):
            run(tool, *flags, mode, c, "-o", directory / f"{name}.{ext}")
        link(directory, name)
    run("zig", "build-obj", zig, "-target", "wasm32-freestanding",
        "-mcpu=baseline+bulk_memory", "-O", "ReleaseFast", "-fllvm",
        f"-femit-bin={directory}/Zig.o", f"-femit-asm={directory}/Zig.s")
    link(directory, "Zig")
    run("asc", ts, "--optimize", "--noAssert", "--runtime", "stub",
        "-o", directory / "AssemblyScript.wasm")
    run("rustc", "--edition=2024", "--crate-type=lib", f"--emit=obj={directory}/Rust.o,asm={directory}/Rust.s",
        "--target=wasm32-unknown-unknown", "-Copt-level=3", "-Ctarget-feature=+bulk-memory",
        "-Ccodegen-units=1", "-Cpanic=abort", "-Csymbol-mangling-version=v0", "--crate-name=rolling", rs)
    symbols = run("llvm-nm", "--defined-only", "--extern-only", directory / "Rust.o")
    rust = {}
    for name in METHODS:
        rust[name], = re.findall(rf" T (_RNvC\w+_7rolling{len(name)}{name}(?:B\w+)?)$", symbols, re.M)
    link(directory, "Rust", rust.values())
    modules = {}
    for name in NUMBER_MODULES if numbers else MODULES:
        path = directory / f"{name}.wasm"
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
    directory = NUMBERS if args.numbers else HERE
    modules = {key: base64.b64encode((directory / f"{key}.wasm").read_bytes()).decode()
               for key in data["modules"]}
    inputs = dict(modules=modules, library=sdk_url(SDK / "library.mjs"), rust=rust,
                  labels=NUMBER_LABELS if args.numbers else LABELS, rounds=args.rounds,
                  count=COUNT, reverse=args.reverse)
    if not args.numbers:
        inputs.update(chunks=sdk_url(SDK / "chunks.mjs"), previous=sdk_url(OLD_SDK))
    for engine in (args.engines[::-1] if args.reverse else args.engines):
        result = measure(engine, inputs, "numbers.js" if args.numbers else "events.js")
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
    cli.add_argument("--numbers", action="store_true", help="compare signed 32-bit event interfaces")
    cli.add_argument("--output", type=Path)
    args = cli.parse_args()
    modules, versions, rust = build(args.native, args.numbers)
    if args.build:
        return
    path = args.output or (NUMBERS if args.numbers else HERE) / ("reverse.json" if args.reverse else "forward.json")
    data = dict(modules=modules, versions=versions, sources=sources(args.numbers), reverse=args.reverse, engines={})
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
            with session.trial("web", "numbers" if args.numbers else "events", int(args.reverse)):
                run_suites(args, data, rust)
        host = audit(log)
        data["conditions"] = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
        data["conditions"].update(profile=host["initial"]["profile"], ac=host["initial"]["ac"],
                                  observer=host["observer"]["affinity"])
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
