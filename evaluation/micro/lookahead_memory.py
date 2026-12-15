"""Read resident pages in separate runs of the pinned lookahead programs."""
import argparse
from collections import Counter
import json
import lzma
import os
from pathlib import Path
from statistics import median

from . import canonical, digest, lookahead, lookahead_replay, marker_memory as memory
from ..contract import require
from ..observe import Capture
from ..observe.report import audit

PATH = lookahead_replay.DEST/"memory.xz"
SEEDS = (61756183,47992313)
LABELS = ("Slop","Prior Slop","GCC C","Clang C","Rust")
PROGRAMS = ("Kern","Prior","GCC","Clang","Rust")


def metadata():
    return dict(programs=lookahead.IMAGES,runner=lookahead.provenance(),
                launcher=digest(Path(memory.__file__).read_bytes()),source=digest(Path(__file__).read_bytes()))


def collect(prepared,cpu,work):
    meta = metadata()
    work.mkdir()
    paths = {p:prepared/p/"program" for p in PROGRAMS}
    for key,path in paths.items():
        require(digest(path.read_bytes())==lookahead.IMAGES[key],"changed memory program")
    saved = os.sched_getaffinity(0)
    runs = []
    for seed in SEEDS:
        rows = {}
        path = work/f"host-{seed}.json"
        with Capture(path,exclude=[cpu]) as capture:
            try:
                os.sched_setaffinity(0,{cpu})
                for i,(name,study) in enumerate(lookahead.STUDIES.items()):
                    cases = {k:v for (_,k),v in study.programs().items()}
                    with capture.trial("markers",name,i):
                        rows[name] = [[k,order,[memory.trial(paths[p],*cases[k]) for p in order]]
                                      for k,order in memory.plan(seed,cases)]
                    del cases
            finally:
                os.sched_setaffinity(0,saved)
            stamp = dict(inputs=meta,seed=seed,cpu=cpu,samples=digest(canonical(rows)))
            capture.metadata.update(stamp)
        host = audit(path)
        require(host["metadata"]==stamp,"changed memory observation")
        summary = {k:host[k] for k in ("metrics","gaps","risks","trace_sha256","samples")}
        summary["observer_cpus"] = host["observer"]["affinity"]
        runs.append(dict(stamp=stamp,host=summary,rows=rows))
    return runs


def replay(runs):
    for seed,run in zip(SEEDS,runs,strict=True):
        stamp,rows,host = run["stamp"],run["rows"],run["host"]
        require(stamp["seed"]==seed and stamp["inputs"]==metadata(),"wrong memory inputs")
        require(stamp["cpu"] not in host["observer_cpus"] and host["samples"]>1,"bad observer")
        require(rows.keys()==lookahead.STUDIES.keys() and stamp["samples"]==digest(canonical(rows)),
                "changed memory samples")
        for group,samples in rows.items():
            keys = [k for _,k in lookahead.STUDIES[group].programs()]
            for (key,peers,values),expected in zip(samples,memory.plan(seed,keys),strict=True):
                require((key,peers)==expected and len(values)==len(peers),"wrong memory order")
                for start,end in values:
                    memory.size_check(start)
                    memory.size_check(end)


def load(path=PATH):
    with lzma.open(path,"rb") as stream:
        raw = stream.read(2**21)
    require(len(raw)<2**21,"excess memory data")
    runs = json.loads(raw)
    replay(runs)
    return runs


def tables(runs):
    sizes = ["| Program | Ready RSS | Done RSS | Ready PSS | Done PSS | Ready private | Done private |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    counts = ["| Marker | Reference | RSS | PSS | Private |","| --- | --- | ---: | ---: | ---: |"]
    med = [{(group,key):item for group in lookahead.STUDIES
            for key,item in memory.medians(run,group,stage).items()} for stage in range(2) for run in runs]
    require(all(m.keys()==med[0].keys() and len(m)==216 for m in med),"wrong memory cases")
    for p,label in zip(PROGRAMS,LABELS,strict=True):
        values = [median(m[k][p][i] for m in med[start:start+2] for k in m)
                  for i in range(3) for start in (0,2)]
        sizes.append("| "+" | ".join([label,*[f"{v:,g}" for v in values]])+" |")
    for start,marker in ((0,"Ready"),(2,"Done")):
        for p,label in zip(PROGRAMS[1:],LABELS[1:],strict=True):
            cells = []
            for i in range(3):
                groups = Counter()
                for k in med[0]:
                    a,b = [m[k]["Kern"][i]-m[k][p][i] for m in med[start:start+2]]
                    groups["lower" if max(a,b)<0 else "higher" if min(a,b)>0 else
                           "same" if a==b==0 else "mixed"] += 1
                cells.append(" / ".join(str(groups[k]) for k in ("lower","same","higher","mixed")))
            counts.append("| "+" | ".join([marker,label,*cells])+" |")
    return "\n".join(sizes),"\n".join(counts)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--collect",nargs=2,type=Path,metavar=("PREPARED","WORK"))
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    path = PATH
    if args.collect:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("choose an available CPU")
        prepared,work = args.collect
        result = collect(prepared.resolve(),args.cpu,work)
        replay(result)
        path = work/PATH.name
        with lzma.open(path,"xb",preset=2) as out:
            out.write(canonical(result))
    print(*tables(load(path)),sep="\n\n")
