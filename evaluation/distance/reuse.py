"""Pair one full solver check with a build of the identical edit-distance task."""
import argparse
import json
import os
from pathlib import Path
import platform
import random
import subprocess
import tempfile

from evaluation.builds import session
from evaluation.stats import require
from evaluation.stats.timings import ratios
from . import oriented
from .inputs import OUT, SRC, digest, expected

REPORT = Path("bench/distance-reuse.json")
ARGS = [str(SRC/"oriented.kn"), "--io", "--opt"]
PLAN = dict(seed=539213, warmup=2, rounds=30, scored=False, queries=36,
            args=ARGS, cache="new session per check and build")
SIDES = ("session", "standalone")
FIELDS = ("check_ns", "build_ns", "pair_ns")
WORDS = [b"",b"ab",b"ba",b"a"*63,b"a"*65,b"b"*128,b"a"*1024]


def binding(*, archived=False):
    # The paired trial predates the session validator's HTTP source change.
    # Bind replay to both original drivers. New collections use live sources.
    def driver(name):
        path = Path(name)
        if archived and path.name in ("session.py","reuse.py"):
            path = Path(__file__).parent/"history"/path.name
        return digest(path.read_bytes())

    race = json.loads(oriented.REPORT.read_bytes())
    image = race["images"]["kern"]
    require(image["source"]=={ARGS[0]:digest(Path(ARGS[0]).read_bytes())}, "wrong program")
    return dict(plan=PLAN, archive=digest(oriented.REPORT.read_bytes()), solver=race["solver"],
                compiler=image["compiler"], binary=image["binary"], output=digest(expected(WORDS)),
                harness={f:driver(f) for f in ("evaluation/builds/session.py",
                         "evaluation/conformance/cache.py","evaluation/distance/reuse.py")})


def schedule():
    rng = random.Random(PLAN["seed"])
    for i in range(-PLAN["warmup"],PLAN["rounds"]):
        yield i,rng.sample(SIDES,2)


def analyze(record, *, archived=True):
    data = binding(archived=archived)
    require(record["plan"]["scored"] is False and all(record[k]==v for k,v in data.items()),"different input")
    cells = {k:[] for k in FIELDS}
    for (i,order),block in zip(schedule(),record["blocks"],strict=True):
        rows = block["trials"]
        require((block["block"],list(rows))==(i,order), "trial order")
        shared = rows["session"]
        require(shared["proof"]==["miss","hit"] and shared["queries"]==PLAN["queries"], "invalid reuse")
        memory = shared["supervisor_kib"]
        require(0 < memory["Pss"] <= memory["Rss"] and 0 <= memory["Private_Dirty"] <= memory["Rss"],
                "supervisor memory")
        for side,row in rows.items():
            require(row["image"]==data["binary"] and row["output"]==data["output"],"invalid executable")
            for k in FIELDS+(("launch_ns","shutdown_ns") if side=="session" else ()):
                require(type(row[k]) is int and row[k]>0, "timing")
            require(row["pair_ns"]>=row["check_ns"]+row["build_ns"]+row.get("launch_ns",0),"pair clock")
        if i>=0:
            for k in FIELDS:
                first = "candidate" if order[0]=="session" else "baseline"
                cells[k].append(dict(first=first,block=str(i),candidate_ok=True,baseline_ok=True,
                                     candidate=shared[k]/1e6,baseline=rows["standalone"][k]/1e6))
    return ratios(cells,tuple(cells),core=False)


def collect():
    data = binding()
    compiler = Path("kern").resolve()
    def installed():
        return (digest(compiler.read_bytes()),digest((compiler.parent/".venv/bin/z3").read_bytes()))
    tools = data["compiler"],data["solver"]
    require(installed()==tools, "compiler or solver changed")
    data.update(blocks=[],affinity=sorted(os.sched_getaffinity(0)),system=platform.release())
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        path = (Path(folder)/"app").resolve()
        for i,order in schedule():
            trials = {}
            for side in order:
                if side=="session":
                    row = session.session(compiler,ARGS,path,PLAN["queries"])
                else:
                    row = session.process(compiler,ARGS,path)
                image = digest(path.read_bytes())
                require(image==data["binary"], "changed binary")
                result = subprocess.run([path,*WORDS],capture_output=True,timeout=10,check=True)
                require(not result.stderr and result.stdout==expected(WORDS), "wrong reply")
                trials[side] = dict(row,image=image,output=digest(result.stdout))
                path.unlink()
            data["blocks"].append(dict(block=i,trials=trials))
    require(installed()==tools,"compiler or solver changed")
    data["estimates"] = analyze(data, archived=False)
    return data


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out",type=Path)
    args = cli.parse_args()
    if args.out:
        require(not args.out.exists(),"choose a new output")
        report = collect()
        with args.out.open("x") as stream:
            print(json.dumps(report,indent=2,allow_nan=False),file=stream)
    else:
        report = json.loads(REPORT.read_bytes())
        require(analyze(report)==report["estimates"],"changed session estimates")
    for name,cell in report["estimates"]["cells"].items():
        print(name,cell["baseline"]["median"],cell["candidate"]["median"],cell["ratio"],cell["simultaneous95"])
