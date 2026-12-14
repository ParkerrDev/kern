"""Rebuild and compare independent halfword sums in the checked frame loop."""
import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import median
import sys

from bench import measure
from build import OUT, SRC, run
from bound_probe import SOURCE, BASE, replace
from pixels import ENGINES, WIDE_SHAPES, KERN, ROUNDS

HERE = OUT / "halfwords"
AS = SRC / "loops.ts"
PEERS = ["AssemblyScript", "AS halfwords"]
NAMES = ["Halfwords", "8ada99d", *PEERS, "Copy"]
INPUTS = (SOURCE, AS, KERN, SRC / "halfwords.py", SRC / "pixels.js",
          SRC / "bench.py", SRC / "bound_probe.py", SRC / "pixels.py", Path("src/wasm_lanes.s"))
PASSES = {key: 600 if key == "panorama" else 360 for key in WIDE_SHAPES}


def adapted():
    text = AS.read_text()
    for old, new in [
        ("i32x4.add(v128.load(at),offset)", "i16x8.add(v128.load(at),offset)"),
        ("v128.and(i32x4.shr_u(pair,9),splat(0x1f001f))", "i16x8.shr_u(pair,11)"),
        ("(a & 16383) | (row << 15)", "((a & 16383) << 2) | (row << 17)"),
        ("v128.or(low,i32x4.shl(high,15))", "v128.or(i32x4.shl(low,2),i32x4.shl(high,17))"),
    ]:
        text = replace(text, old, new)
    return text


def modules():
    HERE.mkdir(parents=True, exist_ok=True)
    run("./kern", "build", KERN, "--target", "wasm32", "--batch", "--simd", "-o", HERE / "Halfwords.wasm")
    run("wat2wasm", SOURCE, "-o", HERE / "8ada99d.wasm")
    changed = HERE / "halfwords.ts"
    changed.write_text(adapted())
    for name, path in zip(PEERS, (AS, changed), strict=True):
        run("asc", path, "--enable", "simd", "--optimize", "--noAssert", "--runtime", "stub",
            "-o", HERE / (name + ".wasm"))
    files, hashes = {}, {}
    for name in NAMES:
        path = HERE / (("Halfwords" if name == "Copy" else name) + ".wasm")
        run("wasm-validate", path)
        wat = run("wasm2wat", path)
        path.with_suffix(".wat").write_text(wat + "\n")
        path.with_suffix(".dis").write_text(run("wasm-objdump", "-d", path) + "\n")
        new = name in ("Halfwords", "Copy", "AS halfwords")
        if wat.count("i16x8.shr_u") != (5 if new else 0) or wat.count("i32x4.dot_i16x8_s") != 5:
            raise ValueError(f"Review cached loop for {name}")
        raw = path.read_bytes()
        hashes[name] = sha256(raw).hexdigest()
        files[name] = base64.b64encode(raw).decode()
    prior = json.loads((SRC / "loops-wide-forward.json").read_text())["modules"]
    if hashes["8ada99d"] != BASE or hashes["AssemblyScript"] != prior["AssemblyScript"]["sha256"]:
        raise ValueError("Historical inputs changed")
    return files, hashes


def study(cpu, shape, files, hashes, output):
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    results = {}
    w, h = WIDE_SHAPES[shape]
    passes = PASSES[shape]
    with Capture(output / f"{shape}.host.json", exclude=[cpu]) as session:
        os.sched_setaffinity(0, [cpu])
        for reverse, side in enumerate(("forward", "reverse")):
            results[side] = {}
            inputs = dict(files=files, labels=NAMES, peers=PEERS, rust="", width=w, height=h,
                          passes=passes, rounds=ROUNDS, reverse=bool(reverse))
            for index, engine in enumerate(ENGINES[::-1] if reverse else ENGINES):
                with session.trial("web", shape, index + len(ENGINES)*reverse):
                    data = measure(engine, inputs, "pixels.js")
                    results[side][engine] = data
                    print(shape, side, engine, *(round(median(data["samples"][n])/passes, 5)
                                                for n in NAMES), flush=True)
    host = audit(output / f"{shape}.host.json")
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    sources = {str(p): sha256(p.read_bytes()).hexdigest() for p in INPUTS}
    tools = {name: run(name, "--version").splitlines()[0] for name in ("asc", "wat2wasm")}
    data = dict(sha256=hashes, affinity=[cpu], conditions=conditions, engines=results,
                sources=sources, tools=tools)
    (output / f"{shape}.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int)
    cli.add_argument("--output", type=Path, default=HERE)
    cli.add_argument("--shapes", nargs="+", choices=WIDE_SHAPES, default=["wide","scene","odd","panorama"])
    args = cli.parse_args()
    files, hashes = modules()
    print(hashes, flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        args.output.mkdir(exist_ok=True, parents=True)
        for stem in args.shapes:
            study(args.cpu, stem, files, hashes, args.output)
