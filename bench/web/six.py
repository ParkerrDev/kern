"""Generate and build the same two-dot algorithm for six Wasm toolchains."""
import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from statistics import median
import sys

from bench import measure
from bound_probe import replace
from build import OUT, SRC, run
from events import link
import halfwords
import palette
from pixels import ENGINES, PEERS, ROUNDS, RUST, WIDE_SHAPES
from swizzle import ORDERS

HERE = OUT / "six"
HISTORY = SRC / "history/palette/scene.json"
LANGS = ("Slop", *PEERS)
MODES = ("portable", "relaxed")
CONTROLS = {"Slop portable":"Portable dot", "Slop relaxed":"Dot",
            "Hoisted portable":"AS portable dot", "Hoisted relaxed":"AS dot"}
COPIES = {"Copy portable":"Slop portable", "Copy relaxed":"Slop relaxed"}
NAMES = tuple(f"{name} {mode}" for mode in MODES for name in LANGS) + tuple(CONTROLS)[2:] + tuple(COPIES)
HOSTED = [name for name in NAMES if not name.startswith(("Slop ", "Copy "))]
PASSES = {k:600 if k == "panorama" else 360 for k in WIDE_SHAPES}
RUST_SRC = RUST.with_name("loops.rs")


def adapt(text, edits):
    for old, new in edits:
        text = replace(text, old, new)
    return text


def c_source(relaxed):
    shift = "wasm_i16x8_shr" if relaxed else "wasm_u16x8_shr"
    lookup = "wasm_i8x16_relaxed_swizzle" if relaxed else "wasm_i8x16_swizzle"
    return adapt((SRC / "loops.c").read_text(), [
        ("add(wasm_v128_load(p), offset)", "wasm_i16x8_add(wasm_v128_load(p), offset)"),
        ("wasm_v128_and(shr(pair,9), splat(0x1f001f))", f"{shift}(pair,11)"),
        ("wasm_i8x16_swizzle(table,index), splat(65538)", f"{lookup}(table,index), splat(4522122)"),
        ("return add(splat(-15987445), mul(lesser(splat(8), sum), splat(859671)));",
         "return wasm_i32x4_dot_i16x8(wasm_i16x8_min(splat(-82247128),sum), splat(834875563));"),
        ("((unsigned)a & 16383) | ((unsigned)row << 15)", "(((unsigned)a & 16383) << 2) | ((unsigned)row << 17)"),
        ("wasm_v128_or(low,wasm_i32x4_shl(high,15))", "wasm_v128_or(wasm_i32x4_shl(low,2),wasm_i32x4_shl(high,17))"),
    ])


def zig_source(relaxed):
    # Both shifts work on the same packed bits. Only the index extension differs.
    halves = "Half" if relaxed else "@Vector(8, u16)"
    source = adapt((SRC / "loops.zig").read_text(), [
        ("const index = ((column +% offset) >> @splat(9)) & splat(0x1f001f);",
         f"const H = {halves};\n    const index = (@as(H, @bitCast(column)) +% @as(H, @bitCast(offset))) >> @splat(11);"),
        ("splat(65538)", "splat(4522122)"),
        ("return splat(-15987445) + @min(splat(8), sum) * splat(859671);",
         """const cap: Half = @bitCast(splat(-82247128));
    return @"llvm.wasm.dot"(@min(cap, @as(Half, @bitCast(sum))), @bitCast(splat(834875563)));"""),
        ("(a & 16383) | (row << 15)", "((a & 16383) << 2) | (row << 17)"),
        ("low | (high << @splat(15))", "(low << @splat(2)) | (high << @splat(17))"),
    ])
    return source.replace("llvm.wasm.swizzle", "llvm.wasm.relaxed.swizzle") if relaxed else source


def rust_source(relaxed):
    shift = "i16x8_shr" if relaxed else "u16x8_shr"
    lookup = "i8x16_relaxed_swizzle" if relaxed else "i8x16_swizzle"
    source = adapt(RUST_SRC.read_text(), [
        ("v128_or,\n};", f"v128_or,\n}};\nuse core::arch::wasm32::{{i16x8_add, i16x8_min, {shift}}};"),
        ("i8x16, i8x16_swizzle,", f"i8x16, {lookup},"),
        ("v128_or(v128_and(low, splat(16383)), shl(high, 15))",
         "v128_or(shl(v128_and(low, splat(16383)), 2), shl(high, 17))"),
        ("v128_and(shr(value, 9), splat(0x001f_001f))", f"{shift}(value, 11)"),
        ("i8x16_swizzle(table, index)", f"{lookup}(table, index)"),
        ("""let glow = min(splat(8), i32x4_dot_i16x8(levels, splat(65538)));
    unpack(add(splat(-15_987_445), mul(glow, splat(859_671))))""",
         """let sum = i32x4_dot_i16x8(levels, splat(4_522_122));
    let fields = i16x8_min(splat(-82_247_128), sum);
    unpack(i32x4_dot_i16x8(fields, splat(834_875_563)))"""),
    ])
    if source.count("cached(add(") != 6:
        raise ValueError("Review the Rust cache reads")
    return source.replace("cached(add(", "cached(i16x8_add(")


def assembly_source(relaxed):
    source = adapt(halfwords.adapted(), [
        ("splat(65538)", "splat(4522122)"),
        ("return i32x4.add(splat(-15987445),i32x4.mul(i32x4.min_s(splat(8),sum),splat(859671)))",
         "return i32x4.dot_i16x8_s(i16x8.min_s(splat(-82247128),sum),splat(834875563))"),
    ])
    if relaxed:
        source = adapt(source, [("i16x8.shr_u(pair,11)", "i16x8.shr_s(pair,11)"),
                                ("i8x16.swizzle(table,index)", "i8x16.relaxed_swizzle(table,index)")])
    return source


def generated():
    return {f"{mode}/frame.{ext}":make(mode == "relaxed") for mode in MODES
            for ext, make in (("c", c_source), ("zig", zig_source), ("rs", rust_source), ("ts", assembly_source))}


def build(folder, relaxed):
    run("./slop", "build", halfwords.KERN, "--target", "wasm32", "--batch",
        "--relaxed-simd" if relaxed else "--simd", "-o", folder / "Slop.wasm")
    for name, tool, mode in (("C", "clang", "c"), ("C++", "clang++", "c++")):
        for flag, ext in (("-S", "s"), ("-c", "o")):
            run(tool, "-x", mode, "--target=wasm32", "-ffreestanding", "-O3", "-msimd128",
                *(["-mrelaxed-simd"] if relaxed else []), flag, folder / "frame.c", "-o", folder / f"{name}.{ext}")
        link(folder, name, ["frame"])
    target = "baseline+simd128" + ("+relaxed_simd" if relaxed else "")
    run("zig", "build-obj", folder / "frame.zig", "-target", "wasm32-freestanding", "-O", "ReleaseFast",
        "-mcpu="+target, "-fllvm", f"-femit-bin={folder}/Zig.o", f"-femit-asm={folder}/Zig.s")
    link(folder, "Zig", ["frame"])
    run("asc", folder / "frame.ts", "--enable", "simd", *(["--enable","relaxed-simd"] if relaxed else []),
        "--optimize", "--noAssert", "--runtime", "stub", "-o", folder / "AssemblyScript.wasm")
    features = "+simd128" + (",+relaxed-simd" if relaxed else "")
    run("rustc", "--edition=2024", "--crate-type=lib", f"--emit=obj={folder}/Rust.o,asm={folder}/Rust.s",
        "--target=wasm32-unknown-unknown", "-Copt-level=3", "-Ccodegen-units=1", "-Cpanic=abort",
        "-Ctarget-feature="+features, "-Csymbol-mangling-version=v0", "-Dwarnings", folder / "frame.rs")
    symbols = run("llvm-nm", "--defined-only", "--extern-only", folder / "Rust.o")
    rust, = re.findall(r" T (_RNvC\w+_5frame5frame(?:B\w+)?)$", symbols, re.M)
    link(folder, "Rust", [rust])
    return rust

def sources():
    inputs = (RUST_SRC, SRC / "loops.c", SRC / "loops.zig", SRC / "events.py", SRC / "six.py")
    generated_hashes = {"generated/"+p:sha256(text.encode()).hexdigest() for p,text in generated().items()}
    return {**palette.sources(), **{str(p):sha256(p.read_bytes()).hexdigest() for p in inputs}, **generated_hashes}


def versions():
    programs = ("asc", "clang", "clang++", "rustc", "wasm-ld", "wasm2wat", "wat2wasm", "llvm-nm")
    return {**{tool:run(tool, "--version").splitlines()[0] for tool in programs}, "zig":run("zig", "version")}


def inspect(path, name):
    run("wasm-validate", path)
    wat = run("wasm2wat", path)
    path.with_suffix(".wat").write_text(wat+"\n")
    path.with_suffix(".dis").write_text(run("wasm-objdump", "-d", path)+"\n")
    relaxed = name.endswith(" relaxed")
    sites = 10 if name.startswith("Rust ") else 5
    counts = {"i16x8.min_s":sites, "i32x4.dot_i16x8_s":sites*2, "i16x8.add":sites,
              "i8x16.relaxed_swizzle":sites if relaxed else 0, "i8x16.swizzle":0 if relaxed else sites,
              "i16x8.shr_s":sites if relaxed else 0, "i16x8.shr_u":0 if relaxed else sites}
    for op, n in counts.items():
        if wat.count(op) != n:
            raise ValueError(f"Review {name} {op} sites")
    return path.read_bytes()


def modules():
    original = json.loads(HISTORY.read_text())["sha256"]
    controls, _ = palette.modules()
    for path, text in generated().items():
        target = HERE / path
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_text(text)
    entries = {"Rust "+mode:build(HERE / mode, mode == "relaxed") for mode in MODES}
    files, hashes = {}, {}
    for name in NAMES[:-2]:
        language, mode = name.split()
        path = HERE / (name+".wasm")
        if language == "Hoisted":
            path.write_bytes(base64.b64decode(controls[CONTROLS[name]]))
        else:
            path.write_bytes((HERE / mode / (language+".wasm")).read_bytes())
        raw = inspect(path, name)
        files[name] = base64.b64encode(raw).decode()
        hashes[name] = sha256(raw).hexdigest()
        if name in CONTROLS and hashes[name] != original[CONTROLS[name]]:
            raise ValueError(f"Control differs from 56dce30 for {name}")
    for copy, source in COPIES.items():
        files[copy], hashes[copy] = files[source], hashes[source]
    driver = replace((SRC / "pixels.js").read_text(),
        "return {width,height,count,passes,order,samples,verified}",
        "return {width,height,count,passes,order,samples,verified,creation:[...runners.keys()]}")
    (HERE / "driver.js").write_text(driver)
    return files, hashes, entries


def study(cpu, folder, shape, files, hashes, entries, metadata):
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    log = folder / f"{shape}.host.json"
    results = {}
    w, h = WIDE_SHAPES[shape]
    with Capture(log, exclude=[cpu]) as session:
        os.sched_setaffinity(0, [cpu])
        for tick, (side, (swap, reverse)) in enumerate(ORDERS.items()):
            results[side] = {}
            ordered = {n:files[n] for n in (NAMES[::-1] if swap else NAMES)}
            payload = dict(files=ordered, labels=NAMES, peers=HOSTED, rust=entries, width=w, height=h,
                           passes=PASSES[shape], rounds=ROUNDS, reverse=reverse)
            for j, engine in enumerate(ENGINES[::-1] if tick % 2 else ENGINES):
                with session.trial("web", shape, tick*len(ENGINES)+j):
                    data = measure(engine, payload, (HERE / "driver.js").resolve())
                    if data["creation"] != list(ordered):
                        raise ValueError(f"Unexpected {engine} creation order")
                    results[side][engine] = data
                    print(shape, side, engine, *(round(median(data["samples"][k])/PASSES[shape], 5)
                                                for k in NAMES), flush=True)
    host = audit(log)
    conditions = {k:host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    data = dict(sha256=hashes, affinity=[cpu], conditions=conditions, engines=results, entries=entries, **metadata)
    (folder / (shape+".json")).write_text(json.dumps(data, separators=(",", ":"))+"\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int)
    cli.add_argument("--output", type=Path, default=HERE)
    args = cli.parse_args()
    metadata = dict(sources=sources(), tools=versions())
    files, hashes, entries = modules()
    print(hashes, flush=True)
    if args.cpu is not None:
        available = os.sched_getaffinity(0)
        if args.cpu not in available:
            cli.error("Supply an available CPU")
        args.output.mkdir(exist_ok=True, parents=True)
        for shape in WIDE_SHAPES:
            os.sched_setaffinity(0, available)
            study(args.cpu, args.output, shape, files, hashes, entries, metadata)
