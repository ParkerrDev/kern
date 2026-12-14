"""Longer blocks for the one span study shape without a constant suffix."""
import argparse
import json
import os
from pathlib import Path
import sys

from bench import measure
from build import SRC
from counter_memory import identity
from pixels import ENGINES, HEIGHT, SPANS, WIDTH, build, fingerprints

PASSES = 600


def sources():
    path = SRC / "span_control.py"
    return {**fingerprints(True, spans=True), str(path): identity(path.read_bytes())["sha256"]}


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--cpu", type=int, required=True)
    cli.add_argument("--reverse", action="store_true")
    args = cli.parse_args()
    if args.cpu not in os.sched_getaffinity(0):
        cli.error("Supply an available --cpu")
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    modules, versions, inputs = build(spans=True)
    inputs.update(width=WIDTH, height=HEIGHT, passes=PASSES, reverse=args.reverse)
    side = "reverse" if args.reverse else "forward"
    path = SPANS / f"control-{side}.json"
    log = path.with_suffix(".host.json")
    results = {}
    with Capture(log, exclude=[args.cpu]) as session:
        os.sched_setaffinity(0, [args.cpu])
        with session.trial("web", "span-control", int(args.reverse)):
            for name in (ENGINES[::-1] if args.reverse else ENGINES):
                results[name] = measure(name, inputs, "pixels.js")
                print(name, results[name]["verified"], flush=True)
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    conditions.update(observer=host["observer"]["affinity"], profile=host["initial"]["profile"],
                      ac=host["initial"]["ac"])
    data = dict(modules=modules, versions=versions, reverse=args.reverse, affinity=[args.cpu],
                conditions=conditions, sources=sources(), engines=results)
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
