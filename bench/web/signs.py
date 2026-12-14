"""Paired measurements of both event widths with a common Wasm caller."""
import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import median
import sys
from zipfile import ZipFile

from bench import measure
from build import OUT, SRC, run
from counter_memory import identity
from events import COUNT, ENGINES, HERE, METHODS, NUMBERS, ROUNDS, build as event_build, sources
from footprint import instructions

RESULT = OUT / "signs"
BASE = "3f69ee1"
SIGNED = "3d3ecec"
LEAF = "33f447f"
STUDIES = {BASE: "signs", SIGNED: "leaf", LEAF: "balance"}
DIGESTS = {
    "da96624f775fccda76609e7ec2bbe81bf893f8ec4cf1f7f1a27701cdf59a0d57": LEAF,
    "5d35b8ad61d0d6f482d7ea8c83cfd2dd11c7509919bf198e246774c8dd666f37": BASE,
    "526c421061c009c2a0a25c86e186e60a60d18ef23441930cdc40c475100037df": SIGNED,
}
WIDTHS = {"i32": (NUMBERS, "rolling-i32.wasm"), "i64": (HERE, "rolling.wasm")}
PEERS = ("C", "C++", "Zig", "AssemblyScript", "Rust")
MODES = ("shared", "fixed", "wasm")


def schedule(base):
    programs = ("Kern", base, *PEERS)
    copies = {**{k: k for k in programs}, "Kern B": "Kern", "Old B": base}
    labels = [f"{width} {mode} {name}" for width in WIDTHS for mode in MODES for name in copies]
    return programs, copies, labels


def fingerprints():
    paths = [SRC / "signs.py", SRC / "signs.js", SRC / "signs.wat.in", SRC / "footprint.py"]
    return {**sources(True), **{str(p): sha256(p.read_bytes()).hexdigest() for p in paths}}


def driver(width):
    size = int(width[1:]) // 8
    pages = COUNT * size * 2 // 65536
    text = (SRC / "signs.wat.in").read_text()
    text = text.replace("WORD", width).replace("STRIDE", str(size)).replace("PAGES", str(pages))
    wat = RESULT / f"loop-{width}.wat"
    wat.write_text(text)
    binary = wat.with_suffix(".wasm")
    run("wat2wasm", wat, "-o", binary)
    run("wasm-validate", binary)
    binary.with_suffix(".dis").write_text(run("wasm-objdump", "-d", binary) + "\n")
    return binary


def build(previous):
    base = DIGESTS.get(sha256(previous.read_bytes()).hexdigest())
    if base is None:
        raise ValueError("Expected an SDK from " + ", ".join(STUDIES))
    programs, copies, labels = schedule(base)
    RESULT.mkdir(exist_ok=True, parents=True)
    modules, payload, rust = {}, {}, {}
    versions = None
    for width, (directory, member) in WIDTHS.items():
        current, tools, rust[width] = event_build(native=True, numbers=width == "i32")
        if versions is not None and versions != tools:
            raise ValueError("Changed toolchain during build")
        versions = tools
        with ZipFile(previous) as archive:
            raw = archive.read("kern-web/" + member)
        old = directory / f"{base}.wasm"
        old.write_bytes(raw)
        run("wasm-validate", old)
        wat = run("wasm2wat", old)
        old.with_suffix(".wat").write_text(wat + "\n")
        old.with_suffix(".dis").write_text(run("wasm-objdump", "-d", old) + "\n")
        count = wat.count("\n  (func ")
        current[base] = dict(**identity(raw), functions=count, optimized=instructions(old, count, True),
                             no_inlining=instructions(old, count, False))
        loop = driver(width)
        modules[width] = {key: current[key] for key in programs}
        modules[width]["loop"] = identity(loop.read_bytes())
        paths = {key: directory / f"{key}.wasm" for key in programs}
        payload[width] = {k: base64.b64encode(p.read_bytes()).decode() for k, p in {**paths, "loop": loop}.items()}
    return modules, versions, dict(files=payload, rust=rust, methods=METHODS, base=base, labels=labels, copies=copies,
                                   count=COUNT, rounds=ROUNDS)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--previous", type=Path, required=True)
    cli.add_argument("--cpu", type=int)
    cli.add_argument("--reverse", action="store_true")
    cli.add_argument("--build", action="store_true")
    args = cli.parse_args()
    modules, versions, inputs = build(args.previous)
    if args.build:
        return
    if args.cpu not in os.sched_getaffinity(0):
        cli.error("Supply an available --cpu")
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    study = STUDIES[inputs["base"]]
    directory = OUT / study
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / ("reverse.json" if args.reverse else "forward.json")
    inputs["reverse"] = args.reverse
    log = path.with_suffix(".host.json")
    results = {}
    with Capture(log, exclude=[args.cpu]) as session:
        os.sched_setaffinity(0, [args.cpu])
        with session.trial("web", study, int(args.reverse)):
            for name in (ENGINES[::-1] if args.reverse else ENGINES):
                results[name] = measure(name, inputs, "signs.js")
                samples = results[name]["samples"]
                for width in WIDTHS:
                    print(name, width, {k: round(median(samples[f"{width} wasm {k}"]), 3)
                                        for k in inputs["copies"]}, flush=True)
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    conditions.update(observer=host["observer"]["affinity"], profile=host["initial"]["profile"],
                      ac=host["initial"]["ac"])
    data = dict(modules=modules, versions=versions, reverse=args.reverse, affinity=[args.cpu],
                conditions=conditions, sources=fingerprints(), engines=results)
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
