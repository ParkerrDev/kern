"""Test moving the ripples quotient into the cached column and row setup."""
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
from pixels import ENGINES

BASE = SRC / "history/70e2a38/ripples-simd.wat"
HERE = OUT / "quotient"
PASSES = 180


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected one match for {old!r}")
    return text.replace(old, new)


def packed(slot):
    # t + (floor(t / 768) << 8). Local 65 contains the multiplier 2731.
    return (f"local.get {slot} local.get {slot} i32.const 8 i32x4.shr_u "
            "local.get 65 i32x4.mul i32.const 13 i32x4.shr_u i32.const 8 i32x4.shl i32x4.add")


def variant(source, fold):
    store = "\n        v128.store align=4"
    source = replace(source, "local.get 59" + store, packed(59) + store)
    setup = "          local.get 86\n          local.set 87"
    row = packed(62) + " i32.const 256 i32x4.splat i32x4.add"
    if fold:
        row += " local.get 44 i32.const 10 i32x4.shl i32x4.sub"
    source = replace(source, setup, f"          {row} local.set 62\n" + setup)
    # Change only the first loop. The direct fallback still receives unscaled values.
    start = source.index("            local.get 59\n            local.get 62")
    end = source.index("            local.set 69", start)
    group = "            local.get 59 local.get 62 i32x4.add i32.const 10 i32x4.shr_u"
    if not fold:
        group += " local.get 44 i32x4.sub"
    return source[:start] + group + "\n" + source[end:]


def modules():
    HERE.mkdir(parents=True, exist_ok=True)
    base = BASE.read_text()
    texts = dict(base=base, scaled=variant(base, False), fold=variant(base, True), copy=base)
    files, hashes = {}, {}
    for key, text in texts.items():
        path = HERE / f"{key}.wat"
        path.write_text(text)
        wasm = path.with_suffix(".wasm")
        run("wat2wasm", path, "-o", wasm)
        run("wasm-validate", wasm)
        data = wasm.read_bytes()
        hashes[key] = sha256(data).hexdigest()
        files[key] = base64.b64encode(data).decode()
    saved = json.loads((SRC / "quotient-probe.json").read_text())
    if hashes != saved["sha256"]:
        raise ValueError("Reassembled modules differ from the recorded probe")
    return files, hashes


def record(results, hashes, cpu, log):
    from evaluation.observe.report import audit
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    data = dict(sha256=hashes, affinity=[cpu], conditions=conditions, engines=results)
    (HERE / "probe.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int, help="Pin and time all engines. Omit to verify binaries only.")
    args = cli.parse_args()
    files, hashes = modules()
    if args.cpu is None:
        print("Verified all four probe binaries")
        return
    if args.cpu not in os.sched_getaffinity(0):
        cli.error("Supply an available --cpu")
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    results = {}
    log = HERE / "probe.host.json"
    with Capture(log, exclude=[args.cpu]) as session:
        os.sched_setaffinity(0, [args.cpu])
        for reverse in (False, True):
            side = "reverse" if reverse else "forward"
            results[side] = {}
            inputs = dict(files=files, labels=list(files), peers=[], rust="", width=960,
                          height=400, passes=PASSES, rounds=7, reverse=reverse)
            for index, engine in enumerate(ENGINES[::-1] if reverse else ENGINES):
                with session.trial("web", "pilot", index + len(ENGINES) * int(reverse)):
                    data = measure(engine, inputs, "pixels.js")
                    results[side][engine] = data
                    print(engine, side, {k: median(v) / PASSES for k, v in data["samples"].items()},
                          flush=True)
    record(results, hashes, args.cpu, log)


if __name__ == "__main__":
    main()
