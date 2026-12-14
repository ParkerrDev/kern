"""Compare packed two-coordinate lengths, with output bit checks on every call."""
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

HERE = OUT / "vectors"
KERN = SDK / "vectors.kn"
PEERS = ("C", "C++", "Rust", "Zig", "AssemblyScript")
SIMD = ("Kern SIMD", *(name + " SIMD" for name in PEERS))
NAMES = ("Kern", "Guarded", *PEERS, *SIMD)
WIDTHS = ("32", "64")
COUNT = 2097152
LABELS = [f"f{w} {name}" for w in WIDTHS for name in NAMES]
EXTS = ("c", "zig", "ts", "rs")


def fingerprints():
    paths = [KERN, SRC / "bench.py", SRC / "vectors.py", SRC / "vectors.js", SRC / "footprint.py"]
    paths += [SRC / f"vectors.{ext}.in" for ext in EXTS]
    return {str(p): identity(p.read_bytes())["sha256"] for p in paths}


def compile_peers(vector):
    tag = " SIMD" if vector else ""
    for ext in EXTS:
        template = (SRC / f"vectors.{ext}.in").read_text()
        parts = []
        for width, real, suffix, mantissa in (("32", "float", "f", 23), ("64", "double", "", 52)):
            sign = 1 << (int(width)-1)
            infinity = sign - (1 << mantissa)
            tokens = dict(width=width, real=real, suffix=suffix, mask=hex(sign-1),
                          inf=hex(infinity), nan=hex(infinity + (1 << (mantissa-1))))
            lanes = 128 // int(width)
            indices = [~(i-lanes) if ext == "zig" and i >= lanes else i for i in range(2*lanes)]
            tokens.update(lanes=str(lanes), vec=f"f{width}x{lanes}",
                          even=", ".join(map(str, indices[::2])), odd=", ".join(map(str, indices[1::2])))
            text = template if vector else re.sub(r"// SIMD.*?// Tail\n *", "", template, flags=re.S)
            for token, value in tokens.items():
                text = text.replace("@" + token + "@", value)
            parts.append(text)
        header = "#![forbid(unsafe_code)]\n\n" if ext == "rs" else ""
        if vector and ext == "c":
            header = "#include <wasm_simd128.h>\n\n"
        (HERE / f"vectors{tag}.{ext}").write_text(header + "\n".join(parts))
    exports = ("batch32", "batch64")
    for name, tool, lang in (("C", "clang", "c"), ("C++", "clang++", "c++")):
        flags = ("-x", lang, "--target=wasm32", "-ffreestanding", "-ffp-contract=off", "-O3")
        name += tag
        if vector:
            flags += ("-msimd128",)
        for mode, ext in (("-S", "s"), ("-c", "o")):
            run(tool, *flags, mode, HERE / f"vectors{tag}.c", "-o", HERE / f"{name}.{ext}")
        link(HERE, name, exports)
    run("zig", "build-obj", HERE / f"vectors{tag}.zig", "-target", "wasm32-freestanding", "-O", "ReleaseFast",
        "-mcpu=baseline+simd128" if vector else "-mcpu=baseline",
        "-fllvm", f"-femit-bin={HERE}/Zig{tag}.o", f"-femit-asm={HERE}/Zig{tag}.s")
    link(HERE, "Zig" + tag, exports)
    run("asc", HERE / f"vectors{tag}.ts", "--optimize", "--noAssert", "--runtime", "stub",
        *(("--enable", "simd") if vector else ()), "-o", HERE / f"AssemblyScript{tag}.wasm")
    run("rustc", "--edition=2024", "--crate-type=lib", f"--emit=obj={HERE}/Rust{tag}.o,asm={HERE}/Rust{tag}.s",
        "--target=wasm32-unknown-unknown", "-Copt-level=3", "-Ccodegen-units=1", "-Cpanic=abort",
        "-Ctarget-feature=+simd128" if vector else "-Ctarget-feature=-simd128",
        "-Csymbol-mangling-version=v0", "--crate-name=vectors", HERE / f"vectors{tag}.rs")
    symbols = run("llvm-nm", "--defined-only", "--extern-only", HERE / f"Rust{tag}.o")
    rust = {}
    for name in exports:
        rust[name], = re.findall(rf" T (_RNvC\w+_7vectors{len(name)}{name}(?:B\w+)?)$", symbols, re.M)
    link(HERE, "Rust" + tag, rust.values())
    return rust


def build():
    HERE.mkdir(exist_ok=True, parents=True)
    versions = {tool: run(tool, "--version").splitlines()[0] for tool in
                ("clang", "clang++", "rustc", "wasm-ld", "wasm2wat", "asc", "node")}
    versions["zig"] = run("zig", "version")
    rust = {"Rust": compile_peers(False), "Rust SIMD": compile_peers(True)}
    # Force the ordinary typed adapter by retaining internal callers. These
    # checks run only at instantiation, outside every timed sample.
    guarded = HERE / "guarded.kn"
    guard = "".join(f"if length{w}(f{w}(3),f{w}(4))!=f{w}(5){{return 1;}}\n" for w in WIDTHS)
    guarded.write_text(KERN.read_text().replace("return 0;", guard + "return 0;"))
    for name, source in (("Kern", KERN), ("Kern SIMD", KERN), ("Guarded", guarded)):
        run("./kern", "build", source, "--target", "wasm32", "--io", "--batch",
            *(("--simd",) if name == "Kern SIMD" else ()), "--export", "length32:f32",
            "--export", "length64:f64", "-o", HERE / f"{name}.wasm")
    modules, files = {}, {}
    for name in NAMES:
        path = HERE / f"{name}.wasm"
        run("wasm-validate", path)
        wat = run("wasm2wat", path)
        path.with_suffix(".wat").write_text(wat + "\n")
        path.with_suffix(".dis").write_text(run("wasm-objdump", "-d", path) + "\n")
        if (name in SIMD) != all(op in wat for op in ("f32x4.sqrt", "f64x2.sqrt")):
            raise ValueError(f"Review SIMD lowering for {name}")
        count = len(bodies(wat))
        data = path.read_bytes()
        modules[name] = dict(**identity(data), functions=count, optimized=instructions(path, count, True),
                             no_inlining=instructions(path, count, False))
        files[name] = base64.b64encode(data).decode()
    return modules, versions, dict(files=files, labels=LABELS, rust=rust, count=COUNT, rounds=ROUNDS)
def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--cpu", type=int)
    cli.add_argument("--reverse", action="store_true")
    cli.add_argument("--build", action="store_true")
    args = cli.parse_args()
    modules, versions, inputs = build()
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
        with session.trial("web", "vectors", int(args.reverse)):
            for name in (ENGINES[::-1] if args.reverse else ENGINES):
                results[name] = measure(name, inputs, "vectors.js")
                samples = results[name]["samples"]
                print(name, {k: round(median(v), 3) for k, v in samples.items()}, flush=True)
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    conditions.update(observer=host["observer"]["affinity"], profile=host["initial"]["profile"],
                      ac=host["initial"]["ac"])
    data = dict(modules=modules, versions=versions, reverse=args.reverse, affinity=[args.cpu],
                conditions=conditions, sources=fingerprints(), engines=results)
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
