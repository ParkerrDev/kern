"""Compare one host call per row with a common in-module loop on the same rows."""
import argparse
import json
import os
from pathlib import Path
import re

from bench import measure
from build import OUT, SRC, run
from count import DIR, encoded
from count_matched import ENGINES
from counter_memory import identity

HERE = OUT / "records"
BASE = "99c53c5"
NAMES = ("Kern", "C", "C++", "AssemblyScript", "Zig", "Rust")
VARIABLE = ("Kern SIMD", "C paired", "C++ paired", "AssemblyScript SIMD", "Zig SIMD", "Rust")
MODES = ("literal", "dynamic", "mixed")
ROUNDS = 15
ROWS = 1048576


def fixed_peers():
    # Give every compiler a literal width in its own source language.
    c = HERE / "fixed.c"
    c.write_text((SRC / "count_matched.c").read_text().replace(
        "unsigned paired(const unsigned char *p, unsigned n, unsigned char key) {",
        "unsigned paired(const unsigned char *p, unsigned char key) { unsigned n = 64;"))
    for label, compiler, mode in (("C", "clang", "c"), ("C++", "clang++", "c++")):
        obj = HERE / f"{label}.o"
        run(compiler, "-x", mode, "--target=wasm32", "-ffreestanding", "-msimd128",
            "-O3", "-c", c, "-o", obj)
        run("wasm-ld", "--no-entry", "--strip-all", "--export=paired", obj, "-o", obj.with_suffix(".wasm"))
    zig = HERE / "fixed.zig"
    zig.write_text((SRC / "count.zig").read_text().replace(
        "fn lanes(data: [*]const u8, n: u32, key: u8) u32 {",
        "fn lanes(data: [*]const u8, key: u8) u32 { const n: u32 = 64;"))
    run("zig", "build-obj", zig, "-target", "wasm32-freestanding", "-mcpu=baseline+simd128",
        "-O", "ReleaseFast", "-fllvm", f"-femit-bin={HERE}/Zig.o")
    run("wasm-ld", "--no-entry", "--strip-all", "--export=lanes", HERE / "Zig.o", "-o", HERE / "Zig.wasm")
    ts = HERE / "fixed.ts"
    ts.write_text((SRC / "count.ts").read_text().replace(
        "function lanes(ptr: usize, n: u32, key: u8): u32 {",
        "function lanes(ptr: usize, key: u8): u32 { let n: u32 = 64"))
    run("asc", ts, "--optimize", "--enable", "simd", "--runtime", "stub", "--noAssert",
        "-o", HERE / "AssemblyScript.wasm")
    # A reference to a fixed array has no length argument.
    rs = HERE / "fixed.rs"
    rs.write_text(Path("bench/rust/src/lib.rs").read_text().replace("data: &[u8]", "data: &[u8; 64]"))
    run("rustc", "--crate-type=lib", "--emit=obj", "--target=wasm32-unknown-unknown", "-Copt-level=3",
        "-Ctarget-feature=+simd128", "-Ccodegen-units=1", "-Cpanic=abort", "-Clink-dead-code",
        "-Csymbol-mangling-version=v0", "--crate-name=lib", rs, "-o", HERE / "Rust.o")
    symbols = run("llvm-nm", "--defined-only", "--extern-only", HERE / "Rust.o")
    rust, = re.findall(r" T (_RNvC\w+_3lib9bytecount(?:B\w+)?)$", symbols, re.M)
    run("wasm-ld", "--no-entry", "--strip-all", f"--export={rust}", HERE / "Rust.o", "-o", HERE / "Rust.wasm")
    return {"C": "paired", "C++": "paired", "Zig": "lanes", "AssemblyScript": "lanes", "Rust": rust}


def body(wat, idx):
    start = wat.index(f"  (func (;{idx};)")
    text = wat[start:].split("\n  (", 1)[0].strip()
    return re.sub(r"^\(func \(;\d+;\) \(type \d+\)", "(func", text)


def assemble(path, text):
    path.with_suffix(".wat").write_text(text + "\n")
    run("wat2wasm", path.with_suffix(".wat"), "-o", path)
    run("wasm-validate", path)
    return path.read_bytes()


def driver(name, path, *, peer=None, dynamic=False):
    # Compare the disassembled functions again after assembly. Only a call
    # index in the old Kern probe changes when dead functions are removed.
    wat = run("wasm2wat", path)
    if dynamic:
        if wat.count("\n  (func (;") != 2 or '(export "count" (func 1))' not in wat:
            raise ValueError("Unexpected variable driver")
        prefix, target = wat[:-1], 1
        original = [body(wat, i) for i in (0, 1)]
    else:
        prefix = '(module (import "bench" "input" (memory 18)) (export "memory" (memory 0)) '
        if peer:
            idx = int(re.search(r'\(export "' + peer + r'" \(func (\d+)\)\)', wat)[1])
            leaf = body(wat, idx)
            if "(param i32 i32) (result i32)" not in leaf or re.search(r"\b(call|global|table|memory|store)\b", leaf):
                raise ValueError(f"Unexpected fixed function in {path}")
            original = [leaf]
            call = "local.get 0 local.get 2 call 0"
        else:
            probe = body(wat, 0)
            if not re.search(r"i64.const 80\s+i64.const 262144", probe):
                raise ValueError("Unexpected Kern buffer or procedure")
            if name == BASE:
                if not probe.endswith("call 5)"):
                    raise ValueError("Missing previous helper")
                original = [probe.replace("call 5)", "call 1)"), body(wat, 5)]
            else:
                if "call " in probe or probe.count("v128.load") != 4:
                    raise ValueError("Expected an inline four-vector count")
                original = [probe]
            call = "local.get 0 i32.const 80 i32.sub i64.extend_i32_u local.get 2 i64.extend_i32_u call 0 i32.wrap_i64"
        target = len(original)
        prefix += "\n".join(original) + f' (func (export "count") (param i32 i32 i32) (result i32) {call})'
    batch = (SRC / "records.wat").read_text().replace("$query", str(target))
    out = HERE / f"{name}.driver.wasm"
    raw = assemble(out, prefix + "\n" + batch + ")")
    result = run("wasm2wat", out)
    if any(body(result, i) != text for i, text in enumerate(original)):
        raise ValueError(f"Driver changed existing instructions in {path}")
    return encoded(raw), dict(original=identity(path.read_bytes()), driver=identity(raw), caller=target+1)


def build():
    HERE.mkdir(exist_ok=True, parents=True)
    exports = fixed_peers()
    run("wat2wasm", SRC / "history" / BASE / "record.wat", "-o", HERE / f"{BASE}.wasm")
    run("./kern", "build", SRC / "record.kn", "--target", "wasm32", "--io", "--stream",
        "--simd", "-o", HERE / "Kern.wasm")
    payload, modules = {}, {}
    for name in (*NAMES, BASE):
        payload[name], modules[name] = driver(name, HERE / f"{name}.wasm", peer=exports.get(name))
    for label, original in zip(NAMES, VARIABLE, strict=True):
        name = label + " variable"
        path = DIR / f"{original}.driver.input.wasm"
        payload[name], modules[name] = driver(name, path, dynamic=True)
    return payload, modules


def sources():
    return {str(path): identity(path.read_bytes())["sha256"] for path in
            [*(SRC / name for name in ("records.py", "records.js", "records.wat", "record.kn",
                                       "count_matched.c", "count.ts", "count.zig", "bench.py")),
             Path("bench/rust/src/lib.rs"), SRC / "history" / BASE / "record.wat"]}


def study(reverse):
    payload, modules = build()
    programs = {n: encoded((HERE / f"{n}.wasm").read_bytes()) for n in ("Kern", BASE)}
    engines = {}
    for engine in ENGINES:
        trials = engines[engine] = {}
        for mode in MODES[::-1] if reverse else MODES:
            group = {k: v for k, v in payload.items() if k.endswith(" variable") == (mode != "literal")}
            if reverse:
                group = dict(reversed(group.items()))
            trials[mode] = measure(engine, dict(modules=group, programs=programs if mode == "literal" else {},
                                               rounds=ROUNDS, rows=ROWS, modes=[mode], previous=BASE), "records.js")
            print(engine, mode, trials[mode]["checks"], flush=True)
    versions = {x: run(x, "--version").splitlines()[0] for x in
                ("clang", "clang++", "llvm-nm", "wasm-ld", "wat2wasm", "wasm2wat", "rustc", "asc")}
    versions["zig"] = run("zig", "version")
    return dict(sources=sources(), modules=modules, versions=versions,
                affinity=sorted(os.sched_getaffinity(0)), reverse=reverse, engines=engines)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--output", type=Path, default=OUT / "records.json")
    cli.add_argument("--build", action="store_true")
    cli.add_argument("--reverse", action="store_true")
    args = cli.parse_args()
    if args.build:
        build()
    else:
        args.output.write_text(json.dumps(study(args.reverse), indent=2) + "\n")
