"""Rebuild the named integer maps, the previous compiler output and direct peers."""
import json
import platform
import re
from pathlib import Path
from zipfile import ZipFile

from build import OUT, SRC, run
from count import encoded
from counter_memory import identity
from records import body
from scan_build import compilers
from vector_code import listing

HERE = OUT / "named-simd"
BASE = "b17ee46c875fa6495c3c20d51368ad2501e3bf7b"
SLOP = Path("docs/web/filters.kn")
ARITY = dict(clip=1, lower=2, middle=3, ascending=3, choose=3, intensity=3, median64=3, choose64=3)
PEERS = ("C", "C++", "C SIMD", "Rust", "Zig", "AssemblyScript")
NAMES = ("Slop", "Prior", *PEERS, "Copy")
CLANG = (("C", "clang", "c"), ("C++", "clang++", "c++"), ("C SIMD", "clang", "c"))


def sources():
    paths = [SLOP, *(SRC / ("filters."+ext) for ext in ("rs", "zig", "ts", "c", "js")),
             *(SRC / name for name in ("filter_build.py", "filter_runs.py", "bench.py",
                                        "scan_build.py", "vector_code.py", "records.py"))]
    return {str(p):identity(p.read_bytes()) for p in paths}


def build_slop():
    flags = ["--target", "wasm32", "--batch", "--no-solver"]
    for key in ARITY:
        flags.extend(["--export", key if key.endswith("64") else key+":i32"])
    with ZipFile("docs/downloads/slop-web.zip") as sdk:
        for name, compiler, suffix in (("Prior", HERE / BASE[:7], ""), ("Slop", "./slop", "-simd")):
            path = HERE / (name+".wasm")
            run(compiler, "build", SLOP, *flags, *(["--simd"] if suffix else []), "-o", path)
            if path.read_bytes() != sdk.read("slop-web/filters-batch"+suffix+".wasm"):
                raise ValueError(f"Wrong packaged {name} binary")
    (HERE / "Copy.wasm").write_bytes((HERE / "Slop.wasm").read_bytes())


def build_peers():
    for name, compiler, language in CLANG:
        args = [compiler, "-x", language, "--target=wasm32", "-ffreestanding", "-msimd128", "-O3"]
        if name == "C SIMD":
            args.append("-DEXPLICIT")
        for mode, ext in (("-S", ".s"), ("-c", ".o")):
            run(*args, mode, SRC / "filters.c", "-o", HERE / (name+ext))
    run("zig", "build-obj", SRC / "filters.zig", "-target", "wasm32-freestanding",
        "-mcpu=baseline+simd128", "-O", "ReleaseFast", "-fllvm", f"-femit-bin={HERE}/Zig.o",
        f"-femit-asm={HERE}/Zig.s")
    run("rustc", "--edition=2024", "--crate-type=lib", "--emit=obj,asm", "--target=wasm32-unknown-unknown",
        "-Copt-level=3", "-Ctarget-feature=+simd128", "-Ccodegen-units=1", "-Cpanic=abort",
        "-Clink-dead-code", "-Csymbol-mangling-version=v0", "-Funsafe_code", "-Dwarnings",
        "--crate-name=filters", SRC / "filters.rs", "--out-dir", HERE)
    symbols = run("llvm-nm", "--defined-only", "--extern-only", HERE / "filters.o")
    rust = {}
    for key in ARITY:
        rust[key], = re.findall(r" T (_RNvC\w+_7filters"+str(len(key))+key+r"(?:B\w+)?)$", symbols, re.M)
    for name in PEERS[:-1]:
        obj = HERE / ("filters.o" if name == "Rust" else name+".o")
        names = rust.values() if name == "Rust" else ARITY
        run("wasm-ld", "--no-entry", "--strip-all", *("--export="+key for key in names),
            obj, "-o", HERE / (name+".wasm"))
    run("asc", SRC / "filters.ts", "--optimize", "--enable", "simd", "--runtime", "stub",
        "--noAssert", "-o", HERE / "AssemblyScript.wasm")
    return rust


def inspect(name, exports, lines):
    wasm = HERE / (name+".wasm")
    run("wasm-validate", wasm)
    wat = run("wasm2wat", wasm)
    if "(import " in wat or '(export "memory" (memory 0))' not in wat:
        raise ValueError(name)
    wasm.with_suffix(".wat").write_text(wat+"\n")
    text = run("node", "--no-liftoff", "--no-wasm-lazy-compilation", "--wasm-num-compilation-tasks=1",
               "--print-wasm-code", "-e", 'new WebAssembly.Module(require("fs").readFileSync(process.argv[1]))', wasm)
    wasm.with_suffix(".asm").write_text(text+"\n")
    maps = {}
    for key, export in exports.items():
        idx = int(re.search(r'\(export "'+re.escape(export)+r'" \(func (\d+)\)\)', wat)[1])
        fn = body(wat, idx)
        code, size = listing(text, idx)
        digest = identity(code.encode())["sha256"]
        lines[digest] = code.splitlines()
        maps[key] = dict(index=idx, export=export, wat=identity(fn.encode()), vectors=fn.count("v128.store"),
                         instructions=size, listing=digest)
    return dict(**identity(wasm.read_bytes()), maps=maps)


def build():
    HERE.mkdir(parents=True, exist_ok=True)
    build_slop()
    rust = build_peers()
    modules, lines, files = {}, {}, {}
    for name in NAMES:
        exports = {k:"map."+k for k in ARITY} if name not in PEERS else (
            rust if name=="Rust" else {k:k for k in ARITY})
        modules[name] = inspect(name, exports, lines)
        files[name] = dict(wasm=encoded((HERE / (name+".wasm")).read_bytes()), exports=exports)
    build = dict(baseline=BASE, versions=compilers(), machine=platform.machine(), sources=sources(), modules=modules)
    (HERE / "builds.json").write_text(json.dumps(build, indent=2)+"\n")
    (HERE / "code.json").write_text(json.dumps(lines, separators=(",", ":"))+"\n")
    for name, spec in modules.items():
        print(name, spec["bytes"], *(f'{v["instructions"]}/{v["vectors"]}' for v in spec["maps"].values()))
    return build, files
