"""Rebuild six optimized utilities in balanced pairs, checking every executable."""
import argparse
import json
import lzma
import os
from pathlib import Path
import random
import shutil
import subprocess
from time import monotonic_ns

from . import ROOT, canonical, digest, mask_sizes, two_fields
from ..contract import require
from ..observe import Capture
from ..observe.report import audit

ARCHIVE = ROOT/"history/mask_builds.xz"
COMPILERS = {
    "original":"d6290ef42abf2297afdcfa3eb233f5d2d2df4f92980bf470245c7d4160f61dad",
    "adjusted":"a5473b00de16e87fd3658c74acd897746ce040dd206bce5b84046e3fd374a66d",
}
SEEDS = (78328873,67429343)
WARM = 4


def schedule(seed):
    rng = random.Random(seed)
    orders = [list(COMPILERS),list(reversed(COMPILERS))]
    balanced = orders*(two_fields.BLOCKS//2)
    names = mask_sizes.NAMES
    per_task = {k:rng.sample(orders*2,WARM)+rng.sample(balanced,len(balanced)) for k in names}
    for i in range(-WARM,two_fields.BLOCKS):
        for key in rng.sample(names,len(names)):
            yield i,key,per_task[key][i+WARM]


def measure(work,tool,tag,images):
    source,flags = mask_sizes.target(tag)
    target = work/"program"
    target.unlink(missing_ok=True)
    cmd = [work/tool,"build",source,"--io","--no-solver",*flags,"--opt","-o",target]
    start = monotonic_ns()
    subprocess.run(cmd,env={"LC_ALL":"C"},capture_output=True,check=True,timeout=30)
    ns = monotonic_ns()-start
    image = digest(target.read_bytes())
    require(image==images[tag][tool],"wrong executable")
    return [tool,ns,image]


def collect(work,cpu,seed,images):
    folder = work/str(seed)
    folder.mkdir()
    before = os.sched_getaffinity(0)
    require(cpu in before and len(before)>1,"need an observer CPU")
    with Capture(folder/"host.json",exclude=[cpu]) as capture:
        try:
            os.sched_setaffinity(0,{cpu})
            rows = []
            with capture.trial("mask","utilities",0):
                for block,key,order in schedule(seed):
                    rows.append([block,key,[measure(work,tool,key,images) for tool in order]])
        finally:
            os.sched_setaffinity(0,before)
        stamp = dict(seed=seed,cpu=cpu,rows=digest(canonical(rows)),images=digest(canonical(images)))
        capture.metadata.update(stamp)
    host = audit(folder/"host.json")
    require(host["metadata"]==stamp and host["observer"]["target_cpus"]==[cpu] and
            host["window"]["completed"] and len(host["trials"])==1 and
            host["trials"][0]["completed"],"incomplete observation")
    notes = {k:host[k] for k in ("metrics","gaps","changes","risks","trace_sha256","samples")}
    notes.update(observer=host["observer"]["affinity"],profile=host["initial"]["profile"],
                 ac=host["initial"]["ac"],interval_ms=host["observer"]["interval_ms"])
    return dict(stamp=stamp,host=notes,rows=rows)


def pins():
    return dict(compilers=COMPILERS,runner=digest(Path(__file__).read_bytes()),
                sizes=digest(Path(mask_sizes.__file__).read_bytes()),
                estimator=digest(Path(two_fields.__file__).read_bytes()))


def replay(data):
    require(data["pins"]==pins(),"changed inputs")
    images = data["images"]
    require(set(images)==set(mask_sizes.NAMES),"different utility set")
    results = {}
    for seed,run in zip(SEEDS,data["runs"],strict=True):
        stamp,rows = run["stamp"],run["rows"]
        require(stamp==dict(seed=seed,cpu=stamp["cpu"],rows=digest(canonical(rows)),
                            images=digest(canonical(images))),"changed run")
        require(stamp["cpu"] not in run["host"]["observer"],"observer shares timing CPU")
        pairs = {}
        for row,(block,key,order) in zip(rows,schedule(seed),strict=True):
            require(row[:2]==[block,key] and [r[0] for r in row[2]]==order,"different order")
            times = {}
            for name,ns,image in row[2]:
                require(type(ns) is int and ns>0 and image==images[key][name],"wrong output or timing")
                times[name] = ns
            if block>=0:
                pairs.setdefault((key,),[]).append((times["adjusted"],times["original"],order[0]=="adjusted"))
        for key,entry in two_fields.estimate(pairs,seed).items():
            results.setdefault(key,[]).append(entry)
    return results


def table(data):
    estimates = replay(data)
    rows = ["| Utility | Adjusted / original, schedule 1 | Schedule 2 | Decision |",
            "| --- | ---: | ---: | --- |"]
    for name in mask_sizes.NAMES:
        values = estimates[name]
        limits = [f'{v["ratio"]:.4f} [{v["low"]:.4f}, {v["high"]:.4f}]' for v in values]
        rows.append(f"| {name} | {limits[0]} | {limits[1]} | {two_fields.verdict(values)} |")
    return "\n".join(rows)


def read(path=ARCHIVE):
    return json.loads(lzma.decompress(path.read_bytes()))


def start(work,cpu,before,after):
    work.mkdir()
    hashes = {}
    for name,tool in zip(COMPILERS,(before,after),strict=True):
        copy = work/name
        shutil.copyfile(tool,copy)
        copy.chmod(0o700)
        hashes[name] = digest(copy.read_bytes())
        stripped = work/"stripped"
        subprocess.run(["objcopy","--strip-debug",copy,stripped],check=True,timeout=15)
        require(digest(stripped.read_bytes())==COMPILERS[name],"different compiler")
    images = dict(mask_sizes.compare(work/"original",work/"adjusted"))
    runs = [collect(work,cpu,seed,images) for seed in SEEDS]
    require(all(digest((work/k).read_bytes())==v for k,v in hashes.items()),"compiler changed")
    return dict(pins=pins(),files=hashes,images=images,runs=runs)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect",type=Path,nargs=3,metavar=("FOLDER","ORIGINAL","ADJUSTED"))
    parser.add_argument("--cpu",type=int)
    args = parser.parse_args()
    if args.collect:
        folder,before,after = (p.resolve() for p in args.collect)
        data = start(folder,args.cpu,before,after)
        target = folder/"builds.xz"
        target.write_bytes(lzma.compress(canonical(data)))
    else:
        target = ARCHIVE
    data = read(target)
    print(mask_sizes.table((k,data["images"][k]) for k in mask_sizes.NAMES))
    print(table(data))
