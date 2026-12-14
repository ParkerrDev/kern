"""Swap the allocation order of duplicate builds and replay the event oracle."""
import argparse
import base64
import json
import os
from pathlib import Path
from statistics import median
import sys

from bench import measure
from counter_memory import identity
from events import COUNT, ENGINES, HERE, METHODS, OLD, OLD_SDK, ROUNDS, SDK, sdk_url, sources

COPIES = {"Kern": "Kern", "old A": OLD, "old B": OLD, "new B": "Kern"}
SIZE = COUNT * 2


def allocation(reverse):
    return ["old A", "Kern", "new B", "old B"] if reverse else list(COPIES)


def fingerprints():
    return {**sources(), "events_control.py": identity(Path(__file__).read_bytes())["sha256"]}


def run(cpu, reverse, path):
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit

    files = {k: (HERE / f"{k}.wasm").read_bytes() for k in ("Kern", OLD, "Chunks")}
    order = allocation(reverse)
    programs = {name: base64.b64encode(files[COPIES[name]]).decode() for name in order}
    # The shared harness also constructs the SDK and byte drivers outside
    # the timer. Only the four raw Wasm instances enter the timed loop.
    programs["Chunks"] = base64.b64encode(files["Chunks"]).decode()
    inputs = dict(modules=programs, library=sdk_url(SDK / "library.mjs"), chunks=sdk_url(SDK / "chunks.mjs"),
                  previous=sdk_url(OLD_SDK), rust=dict.fromkeys(METHODS), labels=list(COPIES),
                  rounds=ROUNDS, count=SIZE, reverse=reverse)
    log = path.with_suffix(".host.json")
    results = {}
    with Capture(log, exclude=[cpu]) as session:
        os.sched_setaffinity(0, [cpu])
        with session.trial("web", "events-control", int(reverse)):
            for name in (ENGINES[::-1] if reverse else ENGINES):
                results[name] = measure(name, inputs, "events.js")
                print(name, {k: round(median(v), 3) for k, v in results[name]["samples"].items()}, flush=True)
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    conditions.update(observer=host["observer"]["affinity"], profile=host["initial"]["profile"],
                      ac=host["initial"]["ac"])
    data = dict(modules={name: identity(raw) for name, raw in files.items()}, copies=COPIES, allocation=order,
                reverse=reverse, affinity=[cpu], conditions=conditions, sources=fingerprints(), engines=results)
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--cpu", type=int, required=True)
    cli.add_argument("--reverse", action="store_true")
    args = cli.parse_args()
    if args.cpu not in os.sched_getaffinity(0):
        cli.error("Select an available logical CPU")
    run(args.cpu, args.reverse, HERE / ("control-reverse.json" if args.reverse else "control-forward.json"))
