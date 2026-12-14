"""Repeat short browser samples with larger inputs and identical-module controls."""
import argparse
import json
import os
import sys
from pathlib import Path
from statistics import median

from bench import measure
from counter_memory import identity
from normalize import HERE, OLD, ROUNDS, SRC, fingerprints, payload

COPIES = {"new A": "Kern SIMD", "old A": OLD, "old B": OLD, "new B": "Kern SIMD"}
ENGINES = ("node", "chromium", "firefox", "webkit")
CASES = {"lf": 32, "crlf": 16, "binary": 16, "dense": 32}


def sources():
    return {**fingerprints(), "normalize_control.py": identity(Path(__file__).read_bytes())["sha256"]}


def run(cpu, reverse, path):
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit

    inputs = payload(reverse, ROUNDS)
    inputs["labels"] = list(COPIES)
    inputs["modules"] = {label: inputs["modules"][src] for label, src in COPIES.items()}
    inputs["cases"] = CASES
    modules = {name: identity((HERE / f"{name}.wasm").read_bytes()) for name in set(COPIES.values())}
    saved = json.loads((SRC / "normalize-forward.json").read_text())
    for name, row in modules.items():
        if any(saved["modules"][name][k] != value for k, value in row.items()):
            raise ValueError(f"Rebuild {name} before running controls")
    log = path.with_suffix(".host.json")
    results = {}
    with Capture(log, exclude=[cpu]) as session:
        os.sched_setaffinity(0, [cpu])
        affinity = sorted(os.sched_getaffinity(0))
        with session.trial("web", "normalize-control", int(reverse)):
            for name in (ENGINES[::-1] if reverse else ENGINES):
                trial = measure(name, inputs, "normalize.js")
                results[name] = trial
                for mode, row in trial["cases"].items():
                    print(name, mode, {k: median(v) for k, v in row["samples"].items()}, flush=True)
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    conditions.update(observer=host["observer"]["affinity"], profile=host["initial"]["profile"],
                      ac=host["initial"]["ac"])
    data = dict(modules=modules, copies=COPIES, reverse=reverse, affinity=affinity,
                conditions=conditions, sources=sources(), engines=results)
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--cpu", type=int, required=True)
    cli.add_argument("--reverse", action="store_true")
    args = cli.parse_args()
    if args.cpu not in os.sched_getaffinity(0):
        cli.error("Select an available logical CPU")
    run(args.cpu, args.reverse, HERE / ("control-reverse.json" if args.reverse else "control-forward.json"))
