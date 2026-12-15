"""Two opposite orders, every implementation in each timed position once per engine."""
import argparse
import json
import os
from pathlib import Path
from statistics import median
import sys

from bench import measure
import filter_build as fb
from records import ENGINES

ROWS, PASSES = 131075, 32
NAMES = (*fb.NAMES, "Reset")
SIDES = ("forward", "reverse")


def orders(reverse):
    # Balanced Latin square. Each ordered pair occurs once as neighbours.
    n = len(NAMES)
    offsets = [0, 1, -1, 2, -2, 3, -3, 4, -4, 5]
    schedule = [[NAMES[(i+j)%n] for j in offsets] for i in range(n)]
    return [order[::-1] for order in schedule[::-1]] if reverse else schedule


def study(cpu, build, files):
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    log = fb.HERE / "host.json"
    files["Reset"] = files["Slop"]
    results = {}
    available = os.sched_getaffinity(0)
    try:
        with Capture(log, exclude=[cpu]) as session:
            os.sched_setaffinity(0, [cpu])
            for i, side in enumerate(SIDES):
                results[side] = {}
                names = NAMES[::-1] if i else NAMES
                payload = dict(files={n:files[n] for n in names}, rows=ROWS, passes=PASSES,
                               arity=fb.ARITY, reverse=bool(i), orders=orders(i))
                for j, engine in enumerate(ENGINES[::-1] if i else ENGINES):
                    with session.trial("web", "named maps", i*len(ENGINES)+j):
                        data = measure(engine, payload, "filters.js")
                        results[side][engine] = data
                        for key, row in data["results"].items():
                            print(side, engine, key, *(round(median(row["samples"][n]),3) for n in NAMES),flush=True)
    finally:
        os.sched_setaffinity(0, available)
    host = audit(log)
    conditions = {k:host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    data = dict(rows=ROWS, passes=PASSES, affinity=[cpu], conditions=conditions, engines=results,
                orders={s:orders(i) for i,s in enumerate(SIDES)}, modules={k:v["sha256"] for k,v in build["modules"].items()})
    (fb.HERE / "runs.json").write_text(json.dumps(data, separators=(",", ":"))+"\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int, help="also run both schedules on this CPU")
    args = cli.parse_args()
    if args.cpu is not None and args.cpu not in os.sched_getaffinity(0):
        cli.error("choose an available CPU")
    build, files = fb.build()
    if args.cpu is not None:
        study(args.cpu, build, files)
