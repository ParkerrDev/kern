"""Compare the optional four-row loop with the two previous scalar loops."""
import argparse
import base64
import json
import os
from pathlib import Path
from statistics import median
import sys

from bench import measure
from build import OUT, SRC, run
import carry
from counter_memory import identity
from events import ENGINES, KERN, METHODS
from footprint import instructions
from normalize_report import read
import rows

HERE = OUT / "unroll"
COPIES = (*carry.COPIES, "Grouped", "Grouped B")
LABELS = [f"{w} {m} {k}" for w in carry.WIDTHS for m in carry.MODES for k in COPIES]


def fingerprints():
    path = SRC / "unroll.py"
    return {**carry.fingerprints(), str(path): identity(path.read_bytes())["sha256"]}


def build(previous):
    modules, versions, inputs = carry.build(previous)
    reference = read("carry-forward.json")
    if modules != reference["modules"] or versions != reference["versions"]:
        raise ValueError("Expected unchanged default compiler output and peer builds")
    inputs["labels"] = LABELS
    for width in carry.WIDTHS:
        directory = HERE / width
        directory.mkdir(exist_ok=True, parents=True)
        path = directory / "Grouped.wasm"
        flags = [arg for name in METHODS for arg in ("--export", name + (":i32" if width == "i32" else ""))]
        run("./kern", "build", KERN, "--target", "wasm32", "--io", "--batch", "--opt", *flags, "-o", path)
        run("wasm-validate", path)
        wat = run("wasm2wat", path)
        path.with_suffix(".wat").write_text(wat + "\n")
        path.with_suffix(".dis").write_text(run("wasm-objdump", "-d", path) + "\n")
        bodies = rows.bodies(wat)
        original = rows.bodies((rows.HERE / width / "Kern.wat").read_text())
        if [i for i, pair in enumerate(zip(bodies, original, strict=True)) if pair[0] != pair[1]] != [6]:
            raise ValueError("Expected only map.push to change")
        data = path.read_bytes()
        modules[width]["Grouped"] = dict(**identity(data), functions=len(bodies),
                                         optimized=instructions(path, len(bodies), True),
                                         no_inlining=instructions(path, len(bodies), False))
        for name in ("Grouped", "Grouped B"):
            inputs["files"][width][name] = base64.b64encode(data).decode()
    return modules, versions, inputs


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--previous", type=Path, required=True)
    cli.add_argument("--cpu", type=int)
    cli.add_argument("--reverse", action="store_true")
    cli.add_argument("--build", action="store_true")
    args = cli.parse_args()
    modules, versions, inputs = build(args.previous)
    if args.build:
        return
    if args.cpu not in os.sched_getaffinity(0):
        cli.error("Supply an available --cpu")
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    path = HERE / ("reverse.json" if args.reverse else "forward.json")
    inputs["reverse"] = args.reverse
    log = path.with_suffix(".host.json")
    results = {}
    with Capture(log, exclude=[args.cpu]) as session:
        os.sched_setaffinity(0, [args.cpu])
        with session.trial("web", "unroll", int(args.reverse)):
            for name in (ENGINES[::-1] if args.reverse else ENGINES):
                results[name] = measure(name, inputs, "rows.js")
                samples = results[name]["samples"]
                print(name, {k: round(median(v), 3) for k, v in samples.items() if "prepared" in k}, flush=True)
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    conditions.update(observer=host["observer"]["affinity"], profile=host["initial"]["profile"],
                      ac=host["initial"]["ac"])
    data = dict(modules=modules, versions=versions, reverse=args.reverse, affinity=[args.cpu],
                conditions=conditions, sources=fingerprints(), engines=results)
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
