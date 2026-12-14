"""Compare byte counters with identical in-memory inputs and one public ABI."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import platform
import re
from statistics import median

from bench import measure
from build import OUT, SRC, run
from counter_memory import prepare, sources

DIR = OUT / "count"


def compile_peers():
    versions = {x: run(x, "--version").splitlines()[0] for x in
                ("clang", "clang++", "llvm-nm", "wasm-ld", "wat2wasm", "wasm2wat", "rustc", "asc")}
    versions["zig"] = run("zig", "version")
    for name, compiler, mode in (("C", "clang", "c"), ("C++", "clang++", "c++")):
        run(compiler, "-x", mode, "--target=wasm32", "-ffreestanding", "-msimd128", "-O3",
            "-c", SRC / "count.c", "-o", DIR / f"{name}.o")
    run("zig", "build-obj", SRC / "count.zig", "-target", "wasm32-freestanding",
        "-mcpu=baseline+simd128", "-O", "ReleaseFast", "-fllvm", f"-femit-bin={DIR}/Zig.o")
    run("asc", SRC / "count.ts", "--optimize", "--enable", "simd", "--runtime", "stub",
        "--noAssert", "-o", DIR / "AssemblyScript.wasm")
    run("rustc", "--crate-type=lib", "--emit=obj", "--target=wasm32-unknown-unknown",
        "-Copt-level=3", "-Ctarget-feature=+simd128", "-Ccodegen-units=1", "-Cpanic=abort",
        "-Clink-dead-code", "-Csymbol-mangling-version=v0", "bench/rust/src/lib.rs",
        "-o", DIR / "Rust.o")
    names = run("llvm-nm", "--defined-only", "--extern-only", DIR / "Rust.o").splitlines()
    symbol, = [line.split()[-1] for line in names
               if re.search(r" T _RNvC\w+_3lib9bytecount(B\w+)?$", line)]
    exports = {}
    for lang in ("C", "C++", "Zig", "AssemblyScript", "Rust"):
        names = [symbol] if lang == "Rust" else ["count", "lanes"]
        if lang in ("C", "C++"):
            names.extend(("wide", "aligned"))
        if lang != "AssemblyScript":
            run("wasm-ld", "--no-entry", "--strip-all", *(f"--export={n}" for n in names),
                DIR / f"{lang}.o", "-o", DIR / f"{lang}.wasm")
        exports[lang] = (lang, names[0])
        if len(names) > 1:
            exports[lang + " SIMD"] = (lang, names[1])
        if len(names) > 2:
            exports[lang + " wide"] = (lang, names[2])
            exports[lang + " aligned"] = (lang, names[3])
    for label, flags in (("Kern", []), ("Kern SIMD", ["--simd"])):
        run("./kern", "build", SRC / "count.kn", "--target", "wasm32", "--io", "--stream",
            *flags, "-o", DIR / f"{label}.wasm")
        exports[label] = (label, "run")
    return versions, exports


def encoded(data):
    return base64.b64encode(data).decode()


def isolate(label, source, export):
    original = DIR / f"{source}.wasm"
    wat = run("wasm2wat", original)
    idx = int(re.search(r'\(export "' + re.escape(export) + r'" \(func (\d+)\)\)', wat)[1])
    kern = export == "run"
    if kern:
        # The only linked helpers here are read, write and countbyte.
        # Reject changes to that shape or an unused last helper.
        idx += 3
        if wat.count("\n  (func (;") != idx + 1 or not re.search(rf"(?m)^ +call {idx}$", wat):
            raise ValueError("Expected countbyte after read and write")
    start = wat.index(f"  (func (;{idx};)")
    body = re.split(r"\n  \(|\n\)$", wat[start:], maxsplit=1)[0].rstrip()
    signature = "(param i64 i64 i64 i64 i64) (result i64)" if kern else "(param i32 i32 i32) (result i32)"
    if signature not in body or re.search(r"\b(call|global|table|memory|store)\b", body):
        raise ValueError(f"Unexpected dependencies or signature in {label}")
    body = re.sub(r"^  \(func \(;\d+;\) \(type \d+\)", "(func $count", body)
    if kern:
        call = """local.get 0 i64.extend_i32_u local.get 1 i64.extend_i32_u i64.const 0
        local.get 1 i64.extend_i32_u local.get 2 i64.extend_i32_u call $count i32.wrap_i64"""
    else:
        call = "local.get 0 local.get 1 local.get 2 call $count"
    path = DIR / f"{label}.driver.wat"
    path.write_text(f"""(module {body}
      (memory (export "memory") 18)
      (func (export "count") (param i32 i32 i32) (result i32) {call}))
""")
    binary = path.with_suffix(".wasm")
    run("wat2wasm", path, "-o", binary)
    run("wasm-validate", binary)
    raw = binary.read_bytes()
    return (dict(original=encoded(original.read_bytes()), driver=encoded(raw), export=export),
            dict(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw), vector="v128" in body,
                 original_sha256=hashlib.sha256(original.read_bytes()).hexdigest()))


def build_counters():
    DIR.mkdir(parents=True, exist_ok=True)
    versions, exports = compile_peers()
    peers, modules, drivers = {}, {}, {}
    for label, (source, export) in exports.items():
        peers[label], modules[label] = isolate(label, source, export)
        raw, drivers[label] = prepare(DIR / f"{label}.driver.wasm")
        peers[label]["driver"] = encoded(raw)
    return versions, peers, modules, drivers


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--engines", nargs="+", default=["node"],
                     choices=["node", "chromium", "firefox", "webkit"])
    cli.add_argument("--rounds", type=int, default=15)
    cli.add_argument("--vary-alignment", action="store_true",
                     help="run four additional sizes rotating all 16 start offsets")
    cli.add_argument("--output", type=Path)
    cli.add_argument("--reverse", action="store_true", help="reverse construction, keep timing order")
    cli.add_argument("--occupied", type=int, choices=range(33), default=0,
                     help="number of live 18-page memories allocated before the common input")
    args = cli.parse_args()
    if args.rounds < 1:
        cli.error("Supply at least one round")
    versions, peers, modules, drivers = build_counters()
    data = dict(machine=platform.machine(), system=platform.system(), versions=versions,
                modules=modules, drivers=drivers, sources=sources(), engines={})
    for engine in args.engines:
        result = measure(engine, dict(peers=peers, rounds=args.rounds, vary=args.vary_alignment,
                                     layout="common", reverse=args.reverse, occupied=args.occupied), "count.js")
        data["engines"][engine] = result
        for size, row in result["samples"].items():
            print(engine, size, {k: round(median(v), 2) for k, v in row.items()}, flush=True)
    output = args.output or OUT / ("count-offsets.json" if args.vary_alignment else "count.json")
    output.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
