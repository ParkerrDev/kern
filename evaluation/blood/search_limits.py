"""Time one through sixteen search workers against the serial byte stream."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import median
import sys

from evaluation.stats import positive, require
from evaluation.stats.timings import ratios
from . import ordered, published as p, uncertainty, workers, widths

RAW = workers.BENCH/"blood-search-limits.jsonl"
INTERVALS = workers.BENCH/"blood-search-limits-intervals.json"
PLAN = dict(seed=460817, warmup=3, runs=30, scored=False)


def jobs(files):
    for key, (label, kind, sides) in zip(workers.KEYS[:4], list(p.grep_cases(files))[:4], strict=True):
        command, *args = sides["kern"]
        require(command == "/lgrep" and kind == "lines", "unexpected search recipe")
        yield key, label, {str(n): [command, f"-j{n}", *args] for n in widths.WIDTHS}


def ids(commands):
    return {key:sha256(json.dumps(argv).encode()).hexdigest() for key,argv in commands.items()}


def context():
    return dict(**PLAN, affinity=sorted(os.sched_getaffinity(0)), host=os.uname().release,
                binary=p.digest(p.TOOLS["lgrep"]), driver=p.digest(Path(__file__)),
                runner=p.digest(p.HERE), source=p.digest(p.ROOT/"utilities/lgrep.kn"),
                corpus=p.tree_digest(p.WORK/"tree")[0], filelist=p.digest(p.WORK/"files.txt"))


def collect(path):
    files = p.fixture_files()
    header = context()
    args = argparse.Namespace(**PLAN)
    with path.open("x") as output:
        def emit(row):
            print(json.dumps(row),file=output,flush=True)
        emit(header)
        for key, label, commands in jobs(files):
            print(key,file=sys.stderr,flush=True)
            row = p.measure(args,label,"lines",commands,lambda r:emit(dict(r,commands=ids(commands))))
            require(row["matched"],"inconsistent normalized output")
        require(context()==header,"inputs changed")
        emit(dict(complete=True,cases=4))


def observations(rows):
    header, *cases, end = rows
    previous, *reference = map(json.loads, ordered.RAW.read_bytes().splitlines())
    files = workers.check_header(previous, ordered=True)
    require(end == dict(complete=True, cases=4) and len(cases)==4, "incomplete search sweep")
    require(header == dict(**PLAN, affinity=previous["affinity"], host=previous["kernel"],
            binary=previous["binaries"]["lgrep"], driver=p.digest(Path(__file__)),
            runner=previous["inputs"]["evaluation/blood/published.py"],
            source=previous["inputs"]["utilities/lgrep.kn"], corpus=previous["corpus_sha256"],
            filelist=previous["filelist"]), "unexpected search sweep")
    cells, medians = {}, {}
    for (key, label, commands), case, ref in zip(jobs(files),cases,reference[:4],strict=True):
        require(case["case"] == label == ref["case"] and case["commands"]==ids(commands), "wrong command")
        uncertainty.validated(header, case, ref, commands.keys())
        expected = ref["sides"][workers.SERIAL]["samples"][0]["stdout_sha256"]
        medians[key] = {}
        for name,side in case["sides"].items():
            require(side["stable"] and all(x["stdout_sha256"]==expected for x in side["samples"]),
                    "ordered search changed stdout")
            elapsed = [positive(x["wall_ns"])/1e6 for x in side["samples"]]
            cpu = [positive(x["cpu_us"]) for x in side["samples"]]
            require((side["median_ms"],side["min_ms"],side["cpu_ms"]) ==
                    (median(elapsed),min(elapsed),median(cpu)/1e3), "incorrect search medians")
            medians[key][name] = dict(wall_ms=median(elapsed),cpu_ms=median(cpu)/1e3)
            if name!="16":
                cells[f"{key} / 16 / {name}"] = workers.pair(case["sides"]["16"],side)
    return medians,cells


def report(path):
    medians,cells = observations(list(map(json.loads,path.read_bytes().splitlines())))
    return dict(scored=False,units="ns",samples_sha256=p.digest(path),medians=medians,
                **ratios(cells,tuple(cells),core=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect",type=Path,help="write a new file before processing")
    args = parser.parse_args()
    if args.collect:
        collect(args.collect)
    print(json.dumps(report(args.collect or RAW),indent=2,allow_nan=False))
