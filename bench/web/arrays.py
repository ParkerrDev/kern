"""Compare fresh and reusable rolling sums across complete SDK calls."""
import argparse
import json
import os
from pathlib import Path
from statistics import median
import sys

from bench import measure
from build import OUT, SRC
import carry
from counter_memory import identity
from events import ENGINES, SDK
from normalize import url
from prior_sdk import LOADERS

HERE = OUT / "arrays"
NAMES = ("Kern", *carry.EXTRA)
MODES = ("fresh", "reuse")
LABELS = [f"{w} {m} {k}" for w in carry.WIDTHS for m in MODES for k in (*NAMES, "Previous", "Kern B")]


def fingerprints():
    paths = [SRC / "arrays.py", SRC / "arrays.js", SDK / "worker.mjs"]
    old = {"abcddf3/" + k: v for k, v in LOADERS.items() if k != "worker.mjs"}
    return {**carry.fingerprints(), **old, **{str(p): identity(p.read_bytes())["sha256"] for p in paths}}


def baseline(directory):
    sources = {}
    for key in ("kern.mjs", "library.mjs"):
        data = (directory / key).read_bytes()
        if identity(data)["sha256"] != LOADERS[key]:
            raise ValueError(f"Expected {key} from abcddf3")
        sources[key] = data
    code = sources["library.mjs"].decode().replace("'./kern.mjs'", "'" + url(sources["kern.mjs"]) + "'")
    return url(code.encode())


def selected(modules):
    return {width: {key: files[key] for key in NAMES} for width, files in modules.items()}


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--previous", type=Path, required=True, help="compiler from 206e386")
    cli.add_argument("--baseline", type=Path, required=True, help="docs/web from abcddf3")
    cli.add_argument("--cpu", type=int, required=True)
    cli.add_argument("--reverse", action="store_true")
    args = cli.parse_args()
    if args.cpu not in os.sched_getaffinity(0):
        cli.error("Supply an available --cpu")
    previous = baseline(args.baseline)
    modules, versions, inputs = carry.build(args.previous)
    inputs.update(files=selected(inputs["files"]), labels=LABELS, previous=previous, reverse=args.reverse)
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    HERE.mkdir(exist_ok=True, parents=True)
    path = HERE / ("reverse.json" if args.reverse else "forward.json")
    log = path.with_suffix(".host.json")
    results = {}
    with Capture(log, exclude=[args.cpu]) as session:
        os.sched_setaffinity(0, [args.cpu])
        with session.trial("web", "arrays", int(args.reverse)):
            for name in (ENGINES[::-1] if args.reverse else ENGINES):
                results[name] = measure(name, inputs, "arrays.js")
                samples = results[name]["samples"]
                print(name, {k: round(median(v), 3) for k, v in samples.items()}, flush=True)
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    conditions.update(observer=host["observer"]["affinity"], profile=host["initial"]["profile"],
                      ac=host["initial"]["ac"])
    data = dict(modules=selected(modules), versions=versions, reverse=args.reverse, affinity=[args.cpu],
                conditions=conditions, sources=fingerprints(), engines=results)
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
