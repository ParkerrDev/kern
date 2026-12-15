"""Export and replay the eight-program window placement study without process names."""
import argparse
import gzip
import json
import lzma
from pathlib import Path

from . import canonical, digest, padding_runs as study, two_fields
from ..contract import require
from ..observe.report import audit

MAX = 16*1024*1024


def paths(folder,name):
    return folder/(name+".json"),folder/(name+".xz")


def capture(root,name,batch):
    build = study.describe(root/"programs")
    inputs = study.inputs(name,batch)
    notes,raw = [],[]
    for seed in study.SEEDS[name]:
        path = root/name/str(seed)
        host = audit(path/"host.json")
        meta = host["metadata"]
        sample = gzip.decompress((path/"samples.gz").read_bytes())
        require(len(sample)<MAX and b"\n" not in sample,"unexpected observation format")
        require(meta==dict(build=build,study=inputs,seed=seed,cpu=meta["cpu"],samples=digest(sample)),
                "changed observation")
        require(len(host["trials"])==1 and host["trials"][0]["completed"],"incomplete observation")
        observer = host["observer"]
        notes.append(dict(seed=seed,cpu=meta["cpu"],samples=meta["samples"],ac=host["initial"]["ac"],
                          profile=host["initial"]["profile"],changes=host["changes"],risks=host["risks"],
                          gaps=host["gaps"],metrics=host["metrics"],readings=host["samples"],
                          observer_cpus=observer["affinity"],interval_ms=observer["interval_ms"],
                          trace_sha256=host["trace_sha256"]))
        raw.append(sample)
    return dict(build=build,inputs=inputs,observations=notes),raw


def estimate(folder,name,info,batch):
    _,archive = paths(folder,name)
    clocks = {k:[] for k in study.CLOCKS}
    require(digest(archive.read_bytes())==info["archive"],"changed samples")
    with lzma.open(archive,"rb") as stream:
        for seed,note in zip(study.SEEDS[name],info["observations"],strict=True):
            raw = stream.readline(MAX+1)
            require(0<len(raw)<=MAX and raw.endswith(b"\n") and digest(raw[:-1])==note["samples"],
                    "wrong run boundary")
            pairs = study.pairs(json.loads(raw),batch,seed)
            for key,estimates in clocks.items():
                estimates.append(two_fields.estimate(pairs[key],seed))
        require(not stream.read(1),"extra samples")
    results = {}
    for key,(a,b) in clocks.items():
        require(a.keys()==b.keys(),"unmatched schedules")
        results[key] = {k:[a[k],b[k]] for k in a}
    return results


def export(root,folder,name):
    report,archive = paths(folder,name)
    batch = study.cases(name)
    info,raw = capture(root,name,batch)
    folder.mkdir(exist_ok=True,parents=True)
    with lzma.open(archive,"xb",preset=2) as out:
        for row in raw:
            out.write(row+b"\n")
    info["archive"] = digest(archive.read_bytes())
    info["measurements"] = estimate(folder,name,info,batch)
    with report.open("x") as out:
        print(json.dumps(info,sort_keys=True,allow_nan=False),file=out)


def load(folder,name,batch):
    report,archive = paths(folder,name)
    info = json.loads(report.read_bytes())
    require(info["archive"]==digest(archive.read_bytes()),"different archive")
    require(info["inputs"]==study.inputs(name,batch),"different study inputs")
    stamps = info["build"]["programs"]
    require(stamps.keys()==study.variants.PINS.keys(),"unexpected program")
    for k,v in stamps.items():
        require(v["image"]==study.variants.PINS[k] and v["source"]==digest(study.variants.source(k).encode()),
                "different program")
    for seed,note in zip(study.SEEDS[name],info["observations"],strict=True):
        require(note["seed"]==seed and note["cpu"] not in note["observer_cpus"]
                and note["readings"]>1,"incorrect host summary")
    require(info["measurements"].keys()==set(study.CLOCKS),"different clocks")
    keys = {f"{k}/{a}/{b}" for k in batch for a,b in study.PAIRS}
    for table in info["measurements"].values():
        require(table.keys()==keys and all(len(row)==2 for row in table.values()),"missing comparisons")
    return info


def reports(folder=study.DEST):
    data = {name:load(folder,name,study.cases(name)) for name in study.SEEDS}
    first = next(iter(data.values()))["build"]
    require(all(v["build"]==first for v in data.values()),"build inputs differ")
    return data


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("groups",nargs="*")
    cli.add_argument("--export",nargs=2,type=Path,metavar=("RUN","DEST"))
    args = cli.parse_args()
    for name in args.groups or study.SEEDS:
        require(name in study.SEEDS,"unknown group")
        if args.export:
            root,folder = args.export
            export(root,folder,name)
            load(folder,name,study.cases(name))
            print(name,"exported both clocks",flush=True)
        else:
            batch = study.cases(name)
            info = load(study.DEST,name,batch)
            require(estimate(study.DEST,name,info,batch)==info["measurements"],"different estimates")
            print(name,"matched replies, orders and estimates on both clocks",flush=True)
