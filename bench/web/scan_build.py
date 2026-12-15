"""Build the same complete row loop with each language's measured byte counter."""
import argparse
import json
import os
from pathlib import Path
import platform
import re

from build import OUT, SRC, run
from counter_memory import identity
from records import body
import records_native
import scan_probes as probes
import scan_sums

HERE = probes.HERE
FILES = {"c": SRC / "count_matched.c", "zig": SRC / "count.zig",
         "ts": SRC / "count.ts", "rs": Path("bench/rust/src/lib.rs")}
NAMES = ("Slop", "Rust", "C", "Prior", "AssemblyScript", "C++", "Zig", "Copy")
MODES = {**probes.MODES, "tiny":(15,0), "wide":(127,384)}
ROUNDS = 13


def sources():
    paths = [*FILES.values(), *(SRC / ("scan_rows."+ext) for ext in FILES),
             SRC / "scan_build.py", SRC / "records_native.py"]
    return {**scan_sums.sources(), **{str(p):identity(p.read_bytes()) for p in paths}}


def compilers():
    versions = {t:run(t, "--version").splitlines()[0] for t in
                ("clang", "clang++", "llvm-nm", "wasm-ld", "wat2wasm", "wasm2wat", "rustc", "asc", "node")}
    versions.update(zig=run("zig", "version"), v8=run("node", "-p", "process.versions.v8"))
    return versions


def build_peers():
    inputs = {ext:HERE / ("rows."+ext) for ext in FILES}
    for ext, path in inputs.items():
        path.write_bytes(FILES[ext].read_bytes()+b"\n"+(SRC / ("scan_rows."+ext)).read_bytes())
    exports = {}
    for name, compiler, lang in (("C", "clang", "c"), ("C++", "clang++", "c++")):
        flags = ("-x", lang, "--target=wasm32", "-ffreestanding", "-msimd128", "-O3")
        run(compiler, *flags, "-S", inputs["c"], "-o", HERE / (name+".s"))
        run(compiler, *flags, "-c", inputs["c"], "-o", HERE / (name+".o"))
        exports[name] = "rows"
    run("zig", "build-obj", inputs["zig"], "-target", "wasm32-freestanding",
        "-mcpu=baseline+simd128", "-O", "ReleaseFast", "-fllvm", f"-femit-bin={HERE}/Zig.o")
    exports["Zig"] = "rows"
    run("rustc", "--edition=2024", "--crate-type=lib", "--emit=obj,asm", "--target=wasm32-unknown-unknown",
        "-Copt-level=3", "-Ctarget-feature=+simd128", "-Ccodegen-units=1", "-Cpanic=abort",
        "-Clink-dead-code", "-Csymbol-mangling-version=v0", "-Funsafe_code", "-Dwarnings",
        "--crate-name=rows", inputs["rs"], "--out-dir", HERE)
    symbols = run("llvm-nm", "--defined-only", "--extern-only", HERE / "rows.o")
    exports["Rust"], = re.findall(r" T (_RNvC\w+_4rows4rows(?:B\w+)?)$", symbols, re.M)
    for name, symbol in exports.items():
        obj = HERE / ("rows.o" if name == "Rust" else name+".o")
        run("wasm-ld", "--no-entry", "--strip-all", "--export="+symbol, obj, "-o", HERE / (name+".wasm"))
    run("asc", inputs["ts"], "--optimize", "--enable", "simd", "--runtime", "stub",
        "--noAssert", "-o", HERE / "AssemblyScript.wasm")
    exports["AssemblyScript"] = "rows"
    return exports


def peer(name, symbol):
    path = HERE / (name+".wasm")
    wat = run("wasm2wat", path)
    path.with_suffix(".wat").write_text(wat+"\n")
    idx = int(re.search(r'\(export "' + symbol + r'" \(func (\d+)\)\)', wat)[1])
    functions = [body(wat, i) for i in range(wat.count("\n  (func (;"))]
    if "(param i32 i32 i32 i32 i32 i32)" not in functions[idx]:
        raise ValueError("Wrong peer ABI")
    if "(import " in wat or any(re.search(r"\b(global|table|call_indirect|memory\.)", f) for f in functions):
        raise ValueError("Unexpected peer dependency")
    wrapper = f"""(func (export "batch") (param i32 i32 i32 i32)
        i32.const 80 i32.const 327680 local.get 0 local.get 1 local.get 2 local.get 3 call {idx})"""
    code, spec, result = probes.driver(name, functions, wrapper, idx)
    if any(body(result, i) != f for i, f in enumerate(functions)):
        raise ValueError(f"Changed compiled instructions in {name}")
    return code, spec


def build():
    _, prototypes = scan_sums.variants()
    files, specs, original = {}, {}, {}
    for name, symbol in build_peers().items():
        files[name], specs[name] = peer(name, symbol)
        original[name] = identity((HERE / (name+".wasm")).read_bytes())
    for name, compiler in (("Prior", probes.OLD), ("Slop", "./slop"), ("Copy", "./slop")):
        batch, leaf = probes.compile_slop(compiler, name)
        files[name], specs[name], result = probes.slop(name, batch, leaf)
        original[name] = identity((HERE / (name+".wasm")).read_bytes())
        if batch != result or specs[name] != prototypes["Prior" if name=="Prior" else "Each"]:
            raise ValueError(f"Unexpected source loop in {name}")
    if specs["C"] != specs["C++"] or original["Copy"] != original["Slop"]:
        raise ValueError("Expected duplicate controls")
    specs = {k:specs[k] for k in NAMES}
    records_native.HERE = HERE
    native = {name:records_native.inspect(name, specs[name]) for name in NAMES}
    data = dict(baseline=probes.BASE, versions=compilers(), machine=platform.machine(), sources=sources(),
                original=original, native=native, modules=specs)
    (HERE / "builds.json").write_text(json.dumps(data, indent=2)+"\n")
    return {k:files[k] for k in NAMES}, specs


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int)
    args = cli.parse_args()
    files, specs = build()
    print(*files, flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        (HERE / "compiled").mkdir(exist_ok=True)
        probes.study(args.cpu, HERE / "compiled", files, specs, rounds=ROUNDS, modes=MODES, fingerprint=sources)
