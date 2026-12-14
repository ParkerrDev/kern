"""Compare ordered search, serial search and the unchanged traversal workloads."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from evaluation.stats import require
from . import published as p, workers

RAW = workers.BENCH/"blood-ordered.jsonl"
INTERVALS = workers.BENCH/"blood-ordered-intervals.json"
PLAN = dict(seed=371429, warmup=3, runs=30, workers=16, scored=False)
SOURCES = ["kern","src/task_workers.s","native/task/workers-x86_64.s",
           "evaluation/blood/published.py","evaluation/blood/ordered.py",
           "utilities/lgrep.kn","utilities/lfind.kn"]


def context():
    files = p.fixture_files()
    for name, (version, expected) in p.BLOOD.items():
        require(p.digest(p.TOOLS[name]) == expected, f"unexpected {name} {version}")
    affinity = sorted(os.sched_getaffinity(0))
    cpu = next(line.split(":",1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
               if line.startswith("model name"))
    return dict(**PLAN, cpu=cpu, kernel=os.uname().release, affinity=affinity, cores=len(affinity),
                sizes={k:path.stat().st_size for k,path in p.TOOLS.items()},
                binaries={k:p.digest(path) for k,path in p.TOOLS.items()},
                versions={k:subprocess.check_output([p.TOOLS[k],"--version"],text=True).splitlines()[0]
                          for k in ("rg","fd")},
                inputs={k:p.digest(p.ROOT/k) for k in SOURCES},
                filelist=p.digest(p.WORK/"files.txt"), corpus_sha256=p.CORPUS[0], tree_files=len(files),
                big_entries=sum(len(dirs)+len(names) for _,dirs,names in os.walk(p.WORK/"big")))


def collect(path):
    header = context()
    files = p.fixture_files()
    recipes = [*p.grep_cases(files),*p.find_cases()]
    with path.open("x") as stream:
        def emit(row):
            print(json.dumps(row),file=stream,flush=True)
        emit(header)
        for label, kind, sides in recipes:
            print(label, file=sys.stderr, flush=True)
            if sides["kern"][0] == "/lgrep":
                sides[workers.SERIAL] = ["/lgrep","-j1",*sides["kern"][1:]]
            row = p.measure(argparse.Namespace(**PLAN), label, kind, sides, emit)
            require(row["matched"], "mismatched normalized results")
            if kind == "lines":
                streams = {s["stdout_sha256"] for key in ("kern", workers.SERIAL)
                           for s in row["sides"][key]["samples"]}
                require(len(streams)==1, "ordered and serial bytes differ")
        require(header == context(), "source, environment or executable changed")
        emit(dict(complete=True, cases=len(recipes)))


def site():
    return workers.site(RAW, INTERVALS, ordered=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect",type=Path,help="write new trials instead of analyzing the archive")
    args = parser.parse_args()
    if args.collect:
        collect(args.collect)
    else:
        print(json.dumps(workers.report(RAW,ordered=True),indent=2,allow_nan=False))
