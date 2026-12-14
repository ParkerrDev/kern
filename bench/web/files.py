"""Measure whole-file line counting with the same input and checked answer."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
import random
from statistics import median

from bench import measure
from build import OUT, SRC, run
from count import compile_peers, DIR, encoded

LABELS = ("Kern SIMD", "Kern consume", "Kern read", "C aligned", "C++ aligned", "Rust", "Zig SIMD",
          "AssemblyScript SIMD")
FIXTURE = OUT / "lines.dat"
SOURCE = Path("examples/linecount.kn")
BLOCK = 65536
SIZE = 16 << 20


def hashes():
    paths = (SRC / "files.js", Path("docs/web/chunks.mjs"), Path("docs/web/kern.mjs"))
    return {p.name: sha256(p.read_bytes()).hexdigest() for p in paths}


def inputs(block):
    seed = random.Random(0x7ac5)
    raw = seed.randbytes(SIZE)
    FIXTURE.write_bytes(raw)
    return dict(bytes=len(raw), sha256=sha256(raw).hexdigest(), expected=raw.count(b"\n"), block=block)


def programs():
    DIR.mkdir(parents=True, exist_ok=True)
    versions, exports = compile_peers()
    peers, modules = {}, {}
    for label in LABELS:
        if label == "Kern consume":
            peers[label] = dict(peers["Kern SIMD"], op="consume")
            modules[label] = modules["Kern SIMD"]
            continue
        if label.startswith("Kern"):
            source = SOURCE if label == "Kern SIMD" else SRC / "copied.kn"
            binary = OUT / (source.stem + ".wasm")
            run("./kern", "build", source, "--target", "wasm32", "--io", "--stream",
                "--chunks", "--simd", "-o", binary)
            op = "step"
        else:
            name, op = exports[label]
            binary = DIR / f"{name}.wasm"
        run("wasm-validate", binary)
        raw = binary.read_bytes()
        peers[label] = dict(wasm=encoded(raw), op=op)
        modules[label] = dict(bytes=len(raw), sha256=sha256(raw).hexdigest())
    return versions, peers, modules


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--engines", nargs="+", default=["node"],
                     choices=("node","chromium","firefox","webkit"))
    cli.add_argument("--rounds", type=int, default=15)
    cli.add_argument("--block", type=int, choices=(4096, BLOCK), default=BLOCK)
    cli.add_argument("--output", type=Path)
    args = cli.parse_args()
    if args.output is None:
        args.output = OUT / ("files.json" if args.block == BLOCK else "files-4k.json")
    if not 1 <= args.rounds <= 1000:
        cli.error("Supply 1 to 1000 rounds")
    versions, peers, modules = programs()
    fixture = inputs(args.block)
    data = dict(machine=platform.machine(), system=platform.system(), modules=modules,
                versions=versions, sources=hashes(), fixture=fixture, rounds=args.rounds, engines={})
    payload = dict(peers=peers, fixture=fixture, file=str(FIXTURE), rounds=args.rounds)
    for key in args.engines:
        result = measure(key,payload,"files.js")
        data["engines"][key] = result
        for mode, rows in result["samples"].items():
            print(key,mode,{k:round(median(v),3) for k,v in rows.items()},flush=True)
    args.output.write_text(json.dumps(data,indent=2)+"\n")


if __name__ == "__main__":
    main()
