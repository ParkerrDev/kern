"""Measure the cost of different worker limits on the four traversal fixtures."""
import argparse
import json
import os
from pathlib import Path
from statistics import median
import sys

from evaluation.stats import positive, require
from evaluation.stats.timings import ratios
from . import published as p, uncertainty, workers

WIDTHS = (1, 2, 4, 6, 8, 10, 12, 16)
PLAN = dict(seed=908631, warmup=3, runs=30, scored=False)
RAW = workers.BENCH/"blood-widths.jsonl"
INTERVALS = workers.BENCH/"blood-widths-intervals.json"


def jobs():
    recipes = [list(p.grep_cases([]))[-1], *p.find_cases()]
    for key, (label, kind, sides) in zip(workers.KEYS[4:], recipes, strict=True):
        command, *args = sides["kern"]
        require(command == "/lfind" and kind == "paths", "unexpected traversal recipe")
        yield key, label, {str(n): [command, f"-j{n}", *args] for n in WIDTHS}


def context():
    return dict(**PLAN, affinity=sorted(os.sched_getaffinity(0)), host=os.uname().release,
                binary=p.digest(p.TOOLS["lfind"]), driver=p.digest(Path(__file__)),
                runner=p.digest(p.HERE), source=p.digest(p.ROOT/"utilities/lfind.kn"),
                corpus=p.tree_digest(p.WORK/"tree")[0], entries=sum(
                    len(dirs)+len(files) for _,dirs,files in os.walk(p.WORK/"big")))


def collect(path):
    p.fixture_files()
    header = context()
    args = argparse.Namespace(**PLAN)
    with path.open("x") as output:
        def emit(row):
            print(json.dumps(row), file=output, flush=True)
        emit(header)
        for key, label, commands in jobs():
            print(key, file=sys.stderr, flush=True)
            p.measure(args, label, "paths", commands,
                      lambda row: emit(dict(row, commands=commands)))
        require(context() == header, "inputs changed")
        emit(dict(complete=True, cases=4))


def observations(rows):
    header, *cases, end = rows
    previous, *reference = map(json.loads, workers.RAW.read_bytes().splitlines())
    require(end == dict(complete=True, cases=4) and len(cases)==4, "incomplete width sweep")
    require(header == dict(**PLAN, affinity=previous["affinity"], host=previous["kernel"],
            binary=previous["binaries"]["lfind"], driver=p.digest(Path(__file__)),
            runner=previous["inputs"]["evaluation/blood/published.py"],
            source=previous["inputs"]["utilities/lfind.kn"], corpus=previous["corpus_sha256"],
            entries=previous["big_entries"]), "unexpected width sweep")
    cells = {}
    medians = {}
    for (key, label, commands), case, ref in zip(jobs(), cases, reference[4:], strict=True):
        require(case["case"] == label == ref["case"] and case["commands"] == commands, "different command")
        uncertainty.validated(header, case, ref, commands.keys())
        medians[key] = {}
        for name, side in case["sides"].items():
            elapsed = [positive(x["wall_ns"])/1e6 for x in side["samples"]]
            cpu = [positive(x["cpu_us"]) for x in side["samples"]]
            require((side["median_ms"],side["min_ms"],side["cpu_ms"]) ==
                    (median(elapsed), min(elapsed), median(cpu)/1e3), "incorrect width medians")
            medians[key][name] = dict(wall_ms=median(elapsed), cpu_ms=median(cpu)/1e3)
            if name != "16":
                cells[f"{key} / 16 / {name}"] = workers.pair(case["sides"]["16"],side)
    return medians, cells


def report(path):
    medians, cells = observations(list(map(json.loads, path.read_bytes().splitlines())))
    return dict(scored=False, units="ns", samples_sha256=p.digest(path), medians=medians,
                **ratios(cells, tuple(cells), core=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect",type=Path, help="write a new file before processing")
    args = parser.parse_args()
    if args.collect:
        collect(args.collect)
    print(json.dumps(report(args.collect or RAW), indent=2, allow_nan=False))
