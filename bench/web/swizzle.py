"""Compare exact swizzles with independent execution and construction orders."""
import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import median
import sys

import halfwords
from bench import measure
from build import OUT, SRC, run
from bound_probe import replace
from pixels import ENGINES, KERN, ROUNDS, WIDE_SHAPES

HERE = OUT / "swizzle"
NAMES = ("Halfwords", "AS halfwords", "Relaxed", "AS relaxed", "AS copy", "Copy")
COPIES = {"Copy":"Relaxed", "AS copy":"AS relaxed"}
PEERS = [n for n in NAMES if n.startswith("AS ")]
INPUTS = (*halfwords.INPUTS, SRC / "swizzle.py", Path("src/wasm.s"), Path("src/driver.s"),
          Path("src/session.s"), SRC / "build.py")
SHAPES = {k: WIDE_SHAPES[k] for k in ("scene", "wide")}
PASSES = 360
# Each half of the session sees both execution orders and both allocations.
ORDERS = {"first":(False, False), "last":(True, True),
          "last_forward":(True, False), "first_reverse":(False, True)}


def files_digest():
    return {str(p):sha256(p.read_bytes()).hexdigest() for p in INPUTS}


def modules():
    HERE.mkdir(parents=True, exist_ok=True)
    standard, originals = halfwords.modules()
    archive = json.loads((SRC / "history/halfwords/scene.json").read_text())
    if originals != archive["sha256"]:
        raise ValueError("Review the two portable builds")
    for name in NAMES[:2]:
        (HERE / (name+".wasm")).write_bytes(base64.b64decode(standard[name]))
    run("./kern", "build", KERN, "--target", "wasm32", "--batch", "--relaxed-simd",
        "-o", HERE / "Relaxed.wasm")
    text = replace(halfwords.adapted(), "i16x8.shr_u(pair,11)", "i16x8.shr_s(pair,11)")
    source = HERE / "swizzle.ts"
    source.write_text(replace(text, "i8x16.swizzle(table,index)", "i8x16.relaxed_swizzle(table,index)"))
    run("asc", source, "--enable", "simd", "--enable", "relaxed-simd", "--optimize", "--noAssert",
        "--runtime", "stub", "-o", HERE / "AS relaxed.wasm")
    files, hashes = {}, {}
    for name in NAMES:
        path = HERE / (COPIES.get(name, name)+".wasm")
        run("wasm-validate", path)
        wat = run("wasm2wat", path)
        path.with_suffix(".wat").write_text(wat+"\n")
        path.with_suffix(".dis").write_text(run("wasm-objdump", "-d", path)+"\n")
        if name not in NAMES[:2]:
            old = NAMES[int(name in PEERS)]
            expected = (HERE / (old+".wat")).read_text().replace("i16x8.shr_u","i16x8.shr_s")
            expected = expected.replace("i8x16.swizzle", "i8x16.relaxed_swizzle")
            if expected.count("i8x16.relaxed_swizzle") != 5 or wat != expected.strip():
                raise ValueError(f"Unexpected instruction change in {name}")
        raw = path.read_bytes()
        files[name] = base64.b64encode(raw).decode()
        hashes[name] = sha256(raw).hexdigest()
    driver = (SRC / "pixels.js").read_text()
    (HERE / "driver.js").write_text(replace(driver, "return {width,height,count,passes,order,samples,verified}",
        "return {width,height,count,passes,order,samples,verified,creation:[...runners.keys()]}"))
    return files, hashes


def inputs(shape, files, order):
    swap, reverse = ORDERS[order]
    w, h = SHAPES[shape]
    data = {name:files[name] for name in (NAMES[::-1] if swap else NAMES)}
    return dict(files=data, labels=NAMES, peers=PEERS, rust="", width=w, height=h,
                passes=PASSES, rounds=ROUNDS, reverse=reverse)


def study(cpu, output, shape, files, hashes):
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    log = output / f"{shape}.host.json"
    results = {}
    with Capture(log, exclude=[cpu]) as session:
        os.sched_setaffinity(0, [cpu])
        for tick, side in enumerate(ORDERS):
            results[side] = {}
            payload = inputs(shape, files, side)
            for j, engine in enumerate(ENGINES[::-1] if tick % 2 else ENGINES):
                with session.trial("web", shape, tick*len(ENGINES)+j):
                    data = measure(engine, payload, (HERE / "driver.js").resolve())
                    if data["creation"] != list(payload["files"]):
                        raise ValueError(f"Order changed in {engine}")
                    results[side][engine] = data
                    print(shape, side, engine, *(round(median(data["samples"][k])/PASSES, 5)
                                                for k in NAMES), flush=True)
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    versions = {tool:run(tool, "--version").splitlines()[0] for tool in ("asc","wasm2wat","wat2wasm")}
    data = dict(sha256=hashes, affinity=[cpu], conditions=conditions, engines=results,
                sources=files_digest(), tools=versions)
    (output / (shape+".json")).write_text(json.dumps(data, separators=(",", ":"))+"\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int)
    cli.add_argument("--output", type=Path, default=HERE)
    args = cli.parse_args()
    files, hashes = modules()
    print(hashes, flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        args.output.mkdir(exist_ok=True, parents=True)
        for shape in SHAPES:
            study(args.cpu, args.output, shape, files, hashes)
