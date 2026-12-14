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
CONTROL = "Kern copy"
LABELS = [*NAMES, CONTROL]
WIDTH, HEIGHT, PASSES, LONG = 960, 400, 24, 120
DIRECT = "56289ca"
LOOP = SRC / "history" / DIRECT / "ripples-simd.wat"
COLUMNS = OUT / "columns"
NARROW = "f2b1a97"
NARROW_WAT = SRC / "history" / NARROW / "ripples-simd.wat"
SMALL = OUT / "columns16"
LIMIT = 16384
SHAPES = {"scene": (960, 400), "odd": (1535, 250), "wide": (2400, 160)}
CACHED = ("Kern SIMD", DIRECT, *PEERS, "Direct AS")
CURRENT = ("Kern SIMD", NARROW, DIRECT, *PEERS, "Direct AS")
WIDE_SHAPES = {**SHAPES, "panorama": (48000, 8)}


SPANS = OUT / "spans"
LOOPS = OUT / "loops"
LOOP_BASE = "15bc956"
LOOP_WAT = SRC / "history" / LOOP_BASE / "ripples-simd.wat"
LANES = OUT / "lanes"
LANE_BASE = "7f138ba"
LANE_WAT = SRC / "history" / LANE_BASE / "ripples-simd.wat"
QUOTIENTS = OUT / "quotients"
CACHED_BASE = "70e2a38"
CACHED_WAT = SRC / "history" / CACHED_BASE / "ripples-simd.wat"
OLDER = tuple("Span " + name for name in PEERS)
PACKED = ("Kern SIMD", CACHED_BASE, *PEERS, *OLDER)
PRECEDING = tuple("Quotient " + name for name in PEERS)
PAIRED = ("Kern SIMD", LANE_BASE, *PEERS, *PRECEDING, *OLDER)
SINGLES = tuple("Lane " + name for name in PEERS)
BATCHED = ("Kern SIMD", LOOP_BASE, *PEERS, *SINGLES, *PRECEDING, *OLDER)
PRIOR = "2ecd748"
PRIOR_WAT = SRC / "history" / PRIOR / "ripples-simd.wat"
REPEATED = ("Kern SIMD", PRIOR, *PEERS, "Column AS")
SPAN_PASSES = {key: 600 if key == "panorama" else LONG for key in WIDE_SHAPES}


def fingerprints(columns=False, narrow=False, spans=False, quotients=False, lanes=False, loops=False):
    paths = [KERN, RUST, PREVIOUS, SRC / "bench.py", SRC / "build.py", SRC / "events.py",
             SRC / "footprint.py", SRC / "rows.py"]
    paths += [SRC / f"pixels.{ext}" for ext in ("py", "js", "c", "ts", "zig")]
    if columns:
        paths.extend((LOOP, RUST.with_name("columns.rs")))
        paths.extend(SRC / f"columns.{ext}" for ext in ("c", "ts", "zig"))
    if loops:
        paths.extend((LOOP_WAT, RUST.with_name("loops.rs")))
        paths.extend(SRC / f"loops.{ext}" for ext in ("c", "ts", "zig"))
    if lanes or loops:
        paths.extend((LANE_WAT, RUST.with_name("lanes.rs")))
        paths.extend(SRC / f"lanes.{ext}" for ext in ("c", "ts", "zig"))
    if quotients or lanes or loops:
        paths.extend((CACHED_WAT, RUST.with_name("packed.rs")))
        paths.extend(SRC / f"packed.{ext}" for ext in ("c", "ts", "zig"))
    if spans or quotients or lanes or loops:
        paths.extend((PRIOR_WAT, RUST.with_name("spans.rs")))
        paths.extend(SRC / f"spans.{ext}" for ext in ("c", "ts", "zig"))
    result = {str(p): identity(p.read_bytes())["sha256"] for p in paths}
    if columns and not narrow:
        result[str(NARROW_WAT)] = identity(NARROW_WAT.read_bytes())["sha256"]
        for ext in ("c", "ts", "zig", "rs"):
            result["expanded/columns." + ext] = identity(expanded(ext))["sha256"]
    return result


def expanded(ext):
    # The retained 16 KiB sources differ from the new loops by one
    # width test. Include the exact expanded inputs in the run hashes.
    path = RUST.with_name("columns.rs") if ext == "rs" else SRC / f"columns.{ext}"
    source = path.read_bytes()
    if source.count(b"2048") != 1:
        raise ValueError(f"Review column limit in {path}")
    return source.replace(b"2048", str(LIMIT).encode())


def peers(directory, stem):
    root = SRC
    rust_path = RUST.with_name(stem+".rs")
    if directory == COLUMNS:
        root = directory
        for ext in ("c", "ts", "zig", "rs"):
            (root / f"columns.{ext}").write_bytes(expanded(ext))
        rust_path = root / "columns.rs"
    for name, tool, mode in (("C", "clang", "c"), ("C++", "clang++", "c++")):
        for flag, ext in (("-S", "s"), ("-c", "o")):
            run(tool, "-x", mode, "--target=wasm32", "-ffreestanding", "-O3", "-msimd128", flag,
                root / f"{stem}.c", "-o", directory / f"{name}.{ext}")
        link(directory, name, ["frame"])
    run("zig", "build-obj", root / f"{stem}.zig", "-target", "wasm32-freestanding", "-O", "ReleaseFast",
        "-mcpu=baseline+simd128", "-fllvm", f"-femit-bin={directory}/Zig.o", f"-femit-asm={directory}/Zig.s")
    link(directory, "Zig", ["frame"])
    run("asc", root / f"{stem}.ts", "--enable", "simd", "--optimize", "--noAssert", "--runtime", "stub",
        "-o", directory / "AssemblyScript.wasm")
    run("rustc", "--edition=2024", "--crate-type=lib", f"--emit=obj={directory}/Rust.o,asm={directory}/Rust.s",
        "--target=wasm32-unknown-unknown", "-Copt-level=3", "-Ccodegen-units=1", "-Cpanic=abort",
        "-Ctarget-feature=+simd128", "-Csymbol-mangling-version=v0", rust_path)
    symbols = run("llvm-nm", "--defined-only", "--extern-only", directory / "Rust.o")
    rust, = re.findall(rf" T (_RNvC\w+_{len(stem)}{stem}5frame(?:B\w+)?)$", symbols, re.M)
    link(directory, "Rust", [rust])
    return rust


def earlier(directory, label, stem):
    prior = directory / stem
    prior.mkdir(exist_ok=True)
    rust = peers(prior, stem)
    for name in PEERS:
        (directory / f"{label} {name}.wasm").write_bytes((prior / f"{name}.wasm").read_bytes())
    return rust


def build(columns=False, narrow=False, spans=False, quotients=False, lanes=False, loops=False):
    if loops:
        directory, names, stem = LOOPS, BATCHED, "loops"
    elif lanes:
        directory, names, stem = LANES, PAIRED, "lanes"
    elif quotients:
        directory, names, stem = QUOTIENTS, PACKED, "packed"
    elif spans:
        directory, names, stem = SPANS, REPEATED, "spans"
    elif columns:
        directory, names, stem = (SMALL, CACHED, "columns") if narrow else (COLUMNS, CURRENT, "columns")
    else:
        directory, names, stem = HERE, NAMES, "pixels"
    directory.mkdir(exist_ok=True, parents=True)
    versions = {tool: run(tool, "--version").splitlines()[0] for tool in
                ("clang", "clang++", "rustc", "wasm-ld", "wasm2wat", "asc", "node")}
    versions["zig"] = run("zig", "version")
    rust = peers(directory, stem)
    if loops or lanes or quotients:
        # Every previous peer can still win the new comparison.
        rust = {"Rust": rust, "Span Rust": earlier(directory, "Span", "spans")}
        if loops or lanes:
            rust["Quotient Rust"] = earlier(directory, "Quotient", "packed")
        if loops:
            rust["Lane Rust"] = earlier(directory, "Lane", "lanes")
            run("wat2wasm", LOOP_WAT, "-o", directory / f"{LOOP_BASE}.wasm")
            run("./kern", "build", KERN, "--target", "wasm32", "--batch", "--simd",
                "-o", directory / "Kern SIMD.wasm")
        elif lanes:
            run("wat2wasm", LANE_WAT, "-o", directory / f"{LANE_BASE}.wasm")
            run("wat2wasm", LOOP_WAT, "-o", directory / "Kern SIMD.wasm")
        else:
            run("wat2wasm", CACHED_WAT, "-o", directory / f"{CACHED_BASE}.wasm")
            run("wat2wasm", LANE_WAT, "-o", directory / "Kern SIMD.wasm")
    elif spans:
        run("wat2wasm", CACHED_WAT, "-o", directory / "Kern SIMD.wasm")
        run("wat2wasm", PRIOR_WAT, "-o", directory / f"{PRIOR}.wasm")
        (directory / "columns.ts").write_bytes(expanded("ts"))
        run("asc", directory / "columns.ts", "--enable", "simd", "--optimize", "--noAssert", "--runtime", "stub",
            "-o", directory / "Column AS.wasm")
    elif columns:
        run("wat2wasm", LOOP, "-o", directory / f"{DIRECT}.wasm")
        if narrow:
            run("wat2wasm", NARROW_WAT, "-o", directory / "Kern SIMD.wasm")
        else:
            run("wat2wasm", NARROW_WAT, "-o", directory / f"{NARROW}.wasm")
            run("wat2wasm", PRIOR_WAT, "-o", directory / "Kern SIMD.wasm")
        run("asc", SRC / "pixels.ts", "--enable", "simd", "--optimize", "--noAssert", "--runtime", "stub",
            "-o", directory / "Direct AS.wasm")
    else:
        run("wat2wasm", PREVIOUS, "-o", directory / f"{BASE}.wasm")
        run("wat2wasm", LOOP, "-o", directory / "Kern SIMD.wasm")
        run("./kern", "build", KERN, "--target", "wasm32", "--batch", "-o", directory / "Kern scalar.wasm")
    modules, files = {}, {}
    for name in names:
        path = directory / f"{name}.wasm"
        run("wasm-validate", path)
        wat = run("wasm2wat", path)
        path.with_suffix(".wat").write_text(wat + "\n")
        path.with_suffix(".dis").write_text(run("wasm-objdump", "-d", path) + "\n")
        functions = bodies(wat)
        if (name not in (BASE, "Kern scalar")) != any("i32x4.mul" in f for f in functions):
            raise ValueError(f"Review packed frame loop in {name}")
        if (loops or lanes) and name in ("Kern SIMD", *PEERS):
            if "i8x16.swizzle" not in wat or "i32x4.dot_i16x8_s" not in wat:
                raise ValueError(f"Missing table lookup or dot product in {name}")
            if loops and wat.count("i32x4.dot_i16x8_s") < 4:
                raise ValueError(f"Missing grouped loop in {name}")
        if (columns or spans or quotients or lanes or loops) and name in ("Kern SIMD", *PEERS):
            if not re.search(r"\bv128\.load\b", wat) or "i16x8.sub_sat_u" not in wat:
                raise ValueError(f"Missing column reuse or saturated subtraction in {name}")
        data = path.read_bytes()
        modules[name] = dict(**identity(data), functions=len(functions),
                             optimized=instructions(path, len(functions), True),
                             no_inlining=instructions(path, len(functions), False))
        files[name] = base64.b64encode(data).decode()
    files[CONTROL] = files["Kern SIMD"]
    others = (*PEERS, "Column AS") if spans else (*PEERS, "Direct AS") if columns else PEERS
    if loops:
        others = (*PEERS, *SINGLES, *PRECEDING, *OLDER)
    elif lanes:
        others = (*PEERS, *PRECEDING, *OLDER)
    elif quotients:
        others = (*PEERS, *OLDER)
    return modules, versions, dict(files=files, labels=[*names, CONTROL], rust=rust, peers=others, rounds=ROUNDS,
                                   width=WIDTH, height=HEIGHT, passes=PASSES)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--cpu", type=int)
    cli.add_argument("--reverse", action="store_true")
    cli.add_argument("--build", action="store_true")
    cli.add_argument("--long", action="store_true", help="time five times as many frames per block")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--columns", choices=WIDE_SHAPES, help="replay the earlier 128 KiB comparison")
    mode.add_argument("--spans", choices=WIDE_SHAPES, help="replay the constant span comparison")
    mode.add_argument("--quotients", choices=WIDE_SHAPES, help="compare packed quotients and prior spans")
    mode.add_argument("--loops", choices=WIDE_SHAPES, help="compare four-vector loops and all three prior sets")
    mode.add_argument("--lanes", choices=WIDE_SHAPES, help="compare paired 16-bit indices and both prior fields")
    args = cli.parse_args()
    if args.build:
        build()
        build(True, narrow=True)
        build(True)
        build(spans=True)
        build(quotients=True)
        build(lanes=True)
        build(loops=True)
        return
    shape = args.loops or args.lanes or args.quotients or args.spans or args.columns
    mode = dict(spans=bool(args.spans), quotients=bool(args.quotients), lanes=bool(args.lanes), loops=bool(args.loops))
    modules, versions, inputs = build(bool(args.columns), **mode)
    if args.cpu not in os.sched_getaffinity(0):
        cli.error("Supply an available --cpu")
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    side = "reverse" if args.reverse else "forward"
    if shape:
        width, height = WIDE_SHAPES[shape]
        inputs.update(width=width, height=height, passes=SPAN_PASSES[shape] if any(mode.values()) else LONG)
        side = shape + "-" + side
    elif args.long:
        inputs["passes"] = LONG
        side = "long-" + side
    directory = LOOPS if args.loops else LANES if args.lanes else QUOTIENTS if args.quotients else (
        SPANS if args.spans else COLUMNS)
    path = (directory if shape else HERE) / f"{side}.json"
    inputs["reverse"] = args.reverse
    log = path.with_suffix(".host.json")
    results = {}
    with Capture(log, exclude=[args.cpu]) as session:
        os.sched_setaffinity(0, [args.cpu])
        with session.trial("web", shape or "pixels", int(args.reverse)):
            for name in (ENGINES[::-1] if args.reverse else ENGINES):
                results[name] = measure(name, inputs, "pixels.js")
                samples = results[name]["samples"]
                print(name, {k: round(median(v) / inputs["passes"], 3) for k, v in samples.items()}, flush=True)
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    conditions.update(observer=host["observer"]["affinity"], profile=host["initial"]["profile"],
                      ac=host["initial"]["ac"])
    data = dict(modules=modules, versions=versions, reverse=args.reverse, affinity=[args.cpu],
                conditions=conditions, sources=fingerprints(bool(shape), **mode), engines=results)
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
