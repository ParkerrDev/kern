"""Isolate bounded work sharing on six directory shapes, keeping the compiler fixed."""
import argparse
from contextlib import chdir
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile

from evaluation.stats import positive, require
from evaluation.stats.timings import ratios
from . import frontier, published as p, workers as w

REPORT = w.BENCH/"traversal-pool.json"
PLAN = dict(scored=False, seed=893433, warmup=3, blocks=30)
SOURCES = {"baseline":w.PRIOR/"lfind.kn", "candidate":p.ROOT/"utilities/lfind.kn"}


def schedule():
    rng = random.Random(PLAN["seed"])
    for block in range(-PLAN["warmup"],PLAN["blocks"]):
        for tree in rng.sample(frontier.TREES,len(frontier.TREES)):
            yield block,tree,rng.sample(list(SOURCES),2)


ARCHIVE = Path(__file__).parent/"archive/pool"


def header(archived=False):
    directory = ARCHIVE if archived else Path(__file__).parent
    images = {}
    for key,archive,revision in (("baseline",w.FRONTIER,"frontier"),("candidate",w.POOL,"pool")):
        with archive.open("rb") as f:
            h = json.loads(f.readline())
        w.check_header(h,ordered=True,revision=revision)
        images[key] = dict(source=p.digest(SOURCES[key]),binary=h["binaries"]["lfind"],size=h["sizes"]["lfind"])
    return dict(**PLAN,images=images, compiler=h["inputs"]["kern"],flags=frontier.FLAGS,arguments=frontier.ARGS,
                launcher=p.digest(p.HERE), runner=p.digest(directory/"sharing.py"), inventory=p.digest(w.LIST),
                recipes=p.digest(Path(frontier.__file__)), validator=p.digest(directory/"workers.py"))


def analyze(record):
    archived = record["plan"]["runner"] == p.digest(ARCHIVE/"sharing.py")
    require(record["plan"]==header(archived) and record["plan"]["scored"] is False, "changed comparison")
    require(sorted(set(record["affinity"])) == record["affinity"] and record["affinity"] and
            record["cpu"] and record["kernel"], "missing machine information")
    recipes = {t:list(frontier.inventory(t)) for t in frontier.TREES}
    cells = {f"{t} / {m}":[] for t in recipes for m in ("wall_ms","cpu_ms")}
    for row,(block,t,order) in zip(record["runs"],schedule(),strict=True):
        trials = row["trials"]
        require((row["block"],row["tree"],list(trials))==(block,t,order),"different schedule")
        for trial in trials.values():
            require(type(trial["exit"]) is int and trial["exit"]==0, "walker failed")
            w.check_listing(recipes[t],trial["output"])
            positive(trial["wall_ns"])
            positive(trial["cpu_us"])
        if block>=0:
            for metric,field,scale in (("wall_ms","wall_ns",1e6),("cpu_ms","cpu_us",1e3)):
                cells[f"{t} / {metric}"].append(dict(block=str(block),first=order[0],candidate_ok=True,
                    baseline_ok=True,**{key:v[field]/scale for key,v in trials.items()}))
    return ratios(cells,tuple(cells),core=False)


def collect(work):
    plan = header()
    from evaluation.builds.prior_compiler import build
    compiler = work.resolve()/"kern"
    build(compiler,pool=True)
    require(p.digest(compiler)==plan["compiler"],"different compiler")
    folders = {"library":p.WORK}
    require(p.fixture_files()==list(frontier.inventory("library")), "changed corpus")
    for tree in frontier.TREES[1:]:
        folders[tree] = work/tree
        for name in frontier.inventory(tree):
            path = work/tree/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.touch(exist_ok=False)
    for key,source in SOURCES.items():
        subprocess.run([compiler,"build",source,*frontier.FLAGS,"-o",work/key],check=True,timeout=30)
        require(p.digest(work/key)==plan["images"][key]["binary"],"different walker")
    out = dict(plan=plan,runs=[],affinity=sorted(os.sched_getaffinity(0)),kernel=os.uname().release,
               cpu=next(x.split(": ",1)[1] for x in Path("/proc/cpuinfo").read_text().splitlines()
                        if x.startswith("model name")))
    for block,tree,order in schedule():
        trials = {}
        with chdir(folders[tree]):
            for key in order:
                chunks = []
                row = p.run_once([str(work/key),*frontier.ARGS],chunks.append)
                output = b"".join(chunks)
                require(output.endswith(b"\n"), "incomplete final name")
                names = sorted(output[:-1].split(b"\n"))
                trials[key] = dict(**row,output=[sha256(b"\n".join(names)).hexdigest(),len(names)])
        out["runs"].append(dict(block=block,tree=tree,trials=trials))
    require(p.digest(compiler)==plan["compiler"] and all(p.digest(work/key)==plan["images"][key]["binary"]
                                                        for key in SOURCES),"changed executable")
    out["estimates"] = analyze(out)
    return out


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path)
    args = parser.parse_args()
    if args.out:
        with tempfile.TemporaryDirectory(dir=p.ROOT/"build") as tmp:
            record = collect(Path(tmp))
        with args.out.open("x") as file:
            print(json.dumps(record,indent=2,allow_nan=False),file=file)
    else:
        record = json.loads(REPORT.read_bytes())
        require(analyze(record)==record["estimates"],"changed estimates")
    for name,c in record["estimates"]["cells"].items():
        print(name,*[round(c[key]["median"],3) for key in ("baseline","candidate")],
              *[round(x,3) for x in (c["ratio"],*c["simultaneous95"])])
