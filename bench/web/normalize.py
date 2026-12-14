"""Build independent streaming CRLF converters and time complete conversions."""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import sys
from random import Random
from statistics import median

from bench import measure
from build import OUT, SRC, run
from count_matched import ENGINES
from counter_memory import identity

HERE = OUT / "normalize"
OLD = "f4e7df9"
BASELINE = SRC / "history" / OLD / "normalize.wat"
RUST = Path("bench/rust/examples/normalize.rs")
KERN = Path("examples/normalize.kn")
SDK = Path("docs/web")
LABELS = ("Kern SIMD", "Kern", OLD, "C", "C++", "Zig", "AssemblyScript", "Rust")
CASES = {"lf": 8, "crlf": 4, "binary": 4, "dense": 8}
ROUNDS = 11
FILES = [SRC / f"normalize.{ext}" for ext in ("py", "js", "c", "zig", "ts")] + [
    RUST, KERN, BASELINE, SRC / "bench.py",
    SDK / "kern.mjs", SDK / "chunks.mjs"]


def fingerprints():
    return {str(p): identity(p.read_bytes())["sha256"] for p in FILES}


def link(label, symbol="normalize"):
    run("wasm-ld", "--no-entry", "--strip-all", "-z", "stack-size=16384",
        "--export=" + symbol, HERE / f"{label}.o", "-o", HERE / f"{label}.wasm")


def build():
    HERE.mkdir(exist_ok=True, parents=True)
    run("wat2wasm", BASELINE, "-o", HERE / f"{OLD}.wasm")
    for label in LABELS[:2]:
        flags = ("--simd",) if label == "Kern SIMD" else ()
        run("./kern", "build", KERN, "--target", "wasm32", "--io", "--stream",
            "--chunks", *flags, "-o", HERE / f"{label}.wasm")
    for label, tool, mode in (("C", "clang", "c"), ("C++", "clang++", "c++")):
        run(tool, "-x", mode, "--target=wasm32", "-msimd128", "-mbulk-memory",
            "-ffreestanding", "-O3", "-c", SRC / "normalize.c", "-o", HERE / f"{label}.o")
        link(label)
    run("zig", "build-obj", SRC / "normalize.zig", "-target", "wasm32-freestanding",
        "-mcpu=baseline+simd128+bulk_memory", "-O", "ReleaseFast", "-fllvm",
        f"-femit-bin={HERE}/Zig.o")
    link("Zig")
    run("asc", SRC / "normalize.ts", "--optimize", "--noAssert", "--enable", "simd",
        "--runtime", "stub", "-o", HERE / "AssemblyScript.wasm")
    run("rustc", "--edition=2024", "--crate-type=lib", "--emit=obj", "--target=wasm32-unknown-unknown",
        "-Copt-level=3", "-Ctarget-feature=+simd128,+bulk-memory", "-Ccodegen-units=1",
        "-Cpanic=abort", "-Csymbol-mangling-version=v0", "--crate-name=convert",
        RUST, "-o", HERE / "Rust.o")
    symbols = run("llvm-nm", "--defined-only", "--extern-only", HERE / "Rust.o")
    rust, = re.findall(r" T (_RNvC\w+_7convert9normalize(?:B\w+)?)$", symbols, re.M)
    link("Rust", rust)
    modules = {}
    for name in LABELS:
        path = HERE / f"{name}.wasm"
        run("wasm-validate", path)
        wat = run("wasm2wat", path)
        if "(import " in wat:
            raise ValueError(f"Unexpected imports in {name}")
        path.with_suffix(".wat").write_text(wat + "\n")
        path.with_suffix(".dis").write_text(run("wasm-objdump", "-d", path) + "\n")
        modules[name] = dict(**identity(path.read_bytes()), simd="v128" in wat)
    versions = {tool: run(tool, "--version").splitlines()[0] for tool in (
        "clang", "clang++", "llvm-nm", "rustc", "asc", "wasm-ld", "wasm2wat", "wat2wasm")}
    versions["zig"] = run("zig", "version")
    return modules, versions


def url(raw):
    return "data:text/javascript;base64," + base64.b64encode(raw).decode()


def fixture(name):
    # Start every tile with a non-LF so replacing pairs commutes with repetition.
    rng = Random(0x5845db13)
    size = 131072
    if name in ("lf", "crlf"):
        data = bytearray()
        while len(data) < size:
            data += b"x" * rng.randint(8, 152) + (b"\n" if name == "lf" else b"\r\n")
        del data[size:]
    elif name == "binary":
        data = bytearray(rng.randbytes(size))
    elif name == "dense":
        data = bytearray(b"x\r\n\r\r\n\x00\xff" * (size // 8))
    else:
        raise ValueError(name)
    data[0] = 120
    if name != "lf":
        data[65535:65537] = b"\r\n"
        data[-1] = 13
    return bytes(data)


def oracle(data):
    return data.replace(b"\r\n", b"\n")


def edges():
    # Check EOF, two consecutive CRs, CRLF across steps, partial groups,
    # every byte value and the maximum output of one full chunk.
    patterns = [b"\r\r\n", b"\x00\xff\r\n", b"\r\na", b"\r\r\rx"]
    small = [(patterns[i % 4] * 32)[:i] for i in range(1, 68)]
    return [*small, bytes(range(256)), b"\r", b"x" * 65536, b"\r", b"\n", b"\r"]


def fixtures():
    def encode(raw):
        return base64.b64encode(raw).decode()

    result = {}
    for mode in CASES:
        raw = fixture(mode)
        result[mode] = dict(input=encode(raw), output=encode(oracle(raw)))
        if mode == "crlf":
            result[mode]["first"] = encode(oracle(raw[:65536]))
    chunks = edges()
    result["edges"] = dict(parts=[encode(x) for x in chunks], output=encode(oracle(b"".join(chunks))))
    return result


def payload(reverse, rounds):
    # Browser and Node use the same SDK. Inline its relative module import
    # for a local, network-free test in an empty browser page.
    sdk = (SDK / "chunks.mjs").read_text().replace("'./kern.mjs'", "'" + url((SDK / "kern.mjs").read_bytes()) + "'")
    modules = {name: base64.b64encode((HERE / f"{name}.wasm").read_bytes()).decode() for name in LABELS}
    return dict(sdk=url(sdk.encode()), modules=modules, labels=[*LABELS, "JavaScript"],
                cases=CASES, fixtures=fixtures(), rounds=rounds, reverse=reverse)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--cpu", type=int, help="pin to a logical CPU and record local host conditions")
    cli.add_argument("--build", action="store_true")
    cli.add_argument("--reverse", action="store_true")
    cli.add_argument("--engines", nargs="+", choices=ENGINES, default=ENGINES)
    cli.add_argument("--rounds", type=int, default=ROUNDS, choices=range(1, 32))
    cli.add_argument("--output", type=Path)
    args = cli.parse_args()
    modules, versions = build()
    if args.build:
        return
    path = args.output or HERE / ("reverse.json" if args.reverse else "forward.json")
    data = dict(modules=modules, versions=versions, sources=fingerprints(), reverse=args.reverse, engines={})
    if args.cpu is None:
        run_suites(args, data)
    else:
        sys.path.insert(0, str(Path.cwd()))
        from evaluation.observe import Capture
        from evaluation.observe.report import audit
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Select an available logical CPU")
        log = path.with_suffix(".host.json")
        with Capture(log, exclude=[args.cpu]) as session:
            os.sched_setaffinity(0, [args.cpu])
            with session.trial("web", "normalize", int(args.reverse)):
                run_suites(args, data)
        host = audit(log)
        data["conditions"] = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
        data["conditions"].update(profile=host["initial"]["profile"], ac=host["initial"]["ac"],
                                  observer=host["observer"]["affinity"])
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n")


def run_suites(args, data):
    data["affinity"] = sorted(os.sched_getaffinity(0))
    inputs = payload(args.reverse, args.rounds)
    for engine in (args.engines[::-1] if args.reverse else args.engines):
        result = measure(engine, inputs, "normalize.js")
        data["engines"][engine] = result
        for case, trial in result["cases"].items():
            print(engine, case, {k: round(median(v), 2) for k, v in trial["samples"].items()}, flush=True)


if __name__ == "__main__":
    main()
