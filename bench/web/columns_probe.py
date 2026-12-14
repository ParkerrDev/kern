"""Compare the two existing paths at fixed area before choosing a width limit."""
import argparse
import base64
import json
import os
from pathlib import Path
import sys

from bench import measure
from build import OUT, SRC, run
from counter_memory import identity
from pixels import ENGINES, NARROW_WAT

WIDTHS = (960, 2400, 3840, 4800, 7680, 12000, 24000, 48000)
COUNT, ROUNDS, PASSES = 384000, 7, 36
LIMITS = {"direct": 0, "reuse": 2147483647}
HERE = OUT / "columns-probe"


def build():
    HERE.mkdir(parents=True, exist_ok=True)
    source = NARROW_WAT.read_text()
    if source.count("i32.const 2048") != 1:
        raise ValueError("Ambiguous frame width check")
    files = {}
    for name, limit in LIMITS.items():
        path = HERE / (name + ".wat")
        path.write_text(source.replace("i32.const 2048", f"i32.const {limit}"))
        wasm = path.with_suffix(".wasm")
        run("wat2wasm", path, "-o", wasm)
        files[name] = wasm.read_bytes()
    return files


def record(path, log, cpu, files, engines):
    from evaluation.observe.report import audit
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    conditions.update(observer=host["observer"]["affinity"], profile=host["initial"]["profile"],
                      ac=host["initial"]["ac"])
    sources = {str(p): identity(p.read_bytes()) for p in (NARROW_WAT, SRC / "pixels.js")}
    data = dict(modules={k: identity(v) for k, v in files.items()}, sources=sources,
                affinity=[cpu], conditions=conditions, engines=engines)
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n")


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--cpu", type=int, required=True)
    args = cli.parse_args()
    if args.cpu not in os.sched_getaffinity(0):
        cli.error("Supply an available --cpu")
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    files = build()
    inputs = {name: base64.b64encode(raw).decode() for name, raw in files.items()}
    log = HERE / "widths.host.json"
    results = {}
    with Capture(log, exclude=[args.cpu]) as session:
        os.sched_setaffinity(0, [args.cpu])
        for n, engine in enumerate(ENGINES):
            with session.trial("web", "widths", n):
                results[engine] = {}
                for width in WIDTHS:
                    payload = dict(files=inputs, labels=list(inputs), peers=[], rust="", rounds=ROUNDS,
                                   width=width, height=COUNT//width, passes=PASSES, reverse=False)
                    results[engine][str(width)] = measure(engine, payload, "pixels.js")
    record(HERE / "widths.json", log, args.cpu, files, results)


if __name__ == "__main__":
    main()
