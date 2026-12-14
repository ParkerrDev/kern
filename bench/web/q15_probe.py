"""Can a rounded multiply replace the variable-count shift in a relaxed lookup?"""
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
import swizzle
from swizzle import ENGINES, ORDERS, PASSES, ROUNDS, SHAPES

HERE = OUT / "q15"
NAMES = ("Q15", "AS q15", "Relaxed", "AS relaxed", "Halfwords", "AS halfwords", "AS copy", "Copy")
PEERS = [name for name in NAMES if name.startswith("AS ")]
COPIES = {"Copy":"Q15", "AS copy":"AS q15"}
BASE = SRC / "history/swizzle/scene.json"


def sources():
    return {**swizzle.files_digest(), str(SRC/"q15_probe.py"):sha256(Path(__file__).read_bytes()).hexdigest()}


def check_lanes():
    # A table entry is represented by its address, with byte zero equal to zero.
    # This checks all possible table contents subject to that single constraint.
    for lane in range(65536):
        signed = ((lane - 1024 + 32768) % 65536) - 32768
        rounded = (signed * 16 + 16384) // 32768
        low, high = rounded % 256, (rounded % 65536) // 256
        expected = lane >> 11
        if expected >= 16:
            expected = 0
        for index, value in ((low, expected), (high, 0)):
            zeroing = index if index < 16 else 0
            wrapping = index % 16 if index < 128 else 0
            if zeroing != value or wrapping != value:
                raise ValueError(f"Lookup mismatch at {lane}, byte {index}")


def transform(wat, peer):
    # Add -1024 once per row in both languages, with independent wrapping.
    store = "i32x4.splat\n          local.set 19" if peer else "v128.or\n        local.set 86"
    bias = "i32.const 1024 i16x8.splat i16x8.sub local.set"
    text = replace(wat, store, store.replace("local.set", bias))
    changed, count = re.subn(r"i32.const 11\s+i16x8.shr_s(?=\s+i8x16.relaxed_swizzle)",
                             "i32.const 16 i16x8.splat i16x8.relaxed_q15mulr_s", text)
    if count != 5 or changed.count("i8x16.relaxed_swizzle") != 5:
        raise ValueError("Review the lookup instructions")
    return changed


def modules():
    check_lanes()
    HERE.mkdir(parents=True, exist_ok=True)
    _, original = swizzle.modules()
    if original != json.loads(BASE.read_text())["sha256"]:
        raise ValueError("Rebuild the comparison at 8bcecea")
    files, hashes = {}, {}
    for name in NAMES[:-2]:
        source = {"Q15":"Relaxed", "AS q15":"AS relaxed"}.get(name, name)
        text = (swizzle.HERE / (source+".wat")).read_text()
        path = HERE / (name+".wasm")
        if source != name:
            text = transform(text, name in PEERS)
        wat = path.with_suffix(".wat")
        wat.write_text(text)
        run("wat2wasm", wat, "-o", path)
        run("wasm-validate", path)
        path.with_suffix(".dis").write_text(run("wasm-objdump", "-d", path)+"\n")
        raw = path.read_bytes()
        hashes[name] = sha256(raw).hexdigest()
        if source == name and hashes[name] != original[name]:
            raise ValueError(f"Round trip changed {name}")
        files[name] = base64.b64encode(raw).decode()
    for copy, source in COPIES.items():
        files[copy], hashes[copy] = files[source], hashes[source]
    return files, hashes


def study(cpu, folder, shape, files, hashes, *, names=NAMES, peers=PEERS, fingerprints=sources):
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    log = folder / f"{shape}.host.json"
    results = {}
    w, h = SHAPES[shape]
    with Capture(log, exclude=[cpu]) as session:
        os.sched_setaffinity(0, [cpu])
        for tick, (side, (swap, reverse)) in enumerate(ORDERS.items()):
            results[side] = {}
            ordered = {n:files[n] for n in (names[::-1] if swap else names)}
            payload = dict(files=ordered, labels=names, peers=peers, rust="", width=w, height=h,
                           passes=PASSES, rounds=ROUNDS, reverse=reverse)
            for j, engine in enumerate(ENGINES[::-1] if tick % 2 else ENGINES):
                with session.trial("web", shape, tick*len(ENGINES)+j):
                    data = measure(engine, payload, (swizzle.HERE / "driver.js").resolve())
                    if data["creation"] != list(ordered):
                        raise ValueError(f"Unexpected {engine} creation order")
                    results[side][engine] = data
                    print(shape, side, engine, *(round(median(data["samples"][k])/PASSES, 5)
                                                for k in names), flush=True)
    host = audit(log)
    conditions = {k:host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    versions = {tool:run(tool, "--version").splitlines()[0] for tool in ("asc","wasm2wat","wat2wasm")}
    data = dict(sha256=hashes, affinity=[cpu], conditions=conditions, engines=results,
                sources=fingerprints(), tools=versions)
    (folder / (shape+".json")).write_text(json.dumps(data, separators=(",", ":"))+"\n")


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
