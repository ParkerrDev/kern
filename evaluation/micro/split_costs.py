"""Paired compiler times and separate ready and done snapshots for split prefixes."""
import argparse
import json
import lzma
import os
from pathlib import Path
import random
import subprocess
from time import monotonic_ns

from . import canonical, digest, images, marker_memory as memory, split_hints as plan
from . import two_fields, window_comparisons as windows
from ..contract import require
from ..observe import Capture
from ..observe.report import audit

SEEDS = (67777099,33223801)
# Dwarf includes the absolute directory. Compare stripped copies but run originals.
COMPILERS = {
    "Prior":"abadf4df8425fdec3174d626f3042db3ca4fe40f6d858d5a9dd38b583990c635",
    "Kern":"816db226abfed87d06e5f9c2ca6d44d49ce1845c37df9905e7dd9b1f44a57f7f",
}


def orders(seed):
    rng = random.Random(seed)
    pair = [list(COMPILERS),list(reversed(COMPILERS))]
    yield from rng.sample(pair,2)
    yield from rng.sample(pair*(two_fields.BLOCKS//2),two_fields.BLOCKS)


def build(work,name):
    output = work/"program"
    output.unlink(missing_ok=True)
    cmd = [work/name,"build","task.kn",*images.KERN,"-o","program"]
    start = monotonic_ns()
    subprocess.run(cmd,cwd=work,env={"LC_ALL":"C"},check=True,capture_output=True,timeout=30)
    duration = monotonic_ns()-start
    image = digest(output.read_bytes())
    require(image==plan.IMAGES[name],"different compiler output")
    return [name,duration,image]


def timing(run):
    seed = run["stamp"]["seed"]
    pairs = []
    for i,(block,order) in enumerate(zip(run["builds"],orders(seed),strict=True)):
        values = {}
        for (key,ns,image),name in zip(block,order,strict=True):
            require(key==name and image==plan.IMAGES[name],"different build order or executable")
            require(type(ns) is int and ns>0,"invalid build duration")
            values[key] = ns
        if i>=2:
            pairs.append((values["Kern"],values["Prior"],order[0]=="Kern"))
    return two_fields.estimate({("build","Kern","Prior"):pairs},seed)["build/Kern/Prior"]


def collect(work,paths,cpu,seed):
    path = work/f"host-{seed}.json"
    saved = os.sched_getaffinity(0)
    rows = {}
    with Capture(path,exclude=[cpu]) as capture:
        try:
            os.sched_setaffinity(0,{cpu})
            with capture.trial("build","window",0):
                builds = [[build(work,name) for name in order] for order in orders(seed)]
            for i,(name,study) in enumerate(plan.STUDIES.items()):
                cases = {k:v for (_,k),v in study.programs().items()}
                with capture.trial("memory",name,i):
                    rows[name] = [[k,peers,[memory.trial(paths[p],*cases[k]) for p in peers]]
                                  for k,peers in memory.plan(seed,cases)]
                del cases
        finally:
            os.sched_setaffinity(0,saved)
        stamp = dict(seed=seed,cpu=cpu,samples=digest(canonical([builds,rows])))
        capture.metadata.update(stamp)
    report = audit(path)
    require(report["metadata"]==stamp,"changed cost metadata")
    host = {k:report[k] for k in ("metrics","gaps","risks","trace_sha256","samples")}
    host["observer_cpus"] = report["observer"]["affinity"]
    return dict(stamp=stamp,host=host,builds=builds,rows=rows)


def pins():
    return dict(compilers=COMPILERS,programs=plan.IMAGES,inputs=plan.provenance(),
                runner=digest(Path(__file__).read_bytes()),launcher=digest(Path(memory.__file__).read_bytes()))


def replay(data):
    require(data["pins"]==pins() and data["originals"].keys()==COMPILERS.keys(),"different cost inputs")
    estimates = []
    for seed,run in zip(SEEDS,data["runs"],strict=True):
        host,stamp,rows = run["host"],run["stamp"],run["rows"]
        require(stamp["seed"]==seed and stamp["cpu"] not in host["observer_cpus"]
                and host["samples"]>1,"invalid observation")
        require(stamp["samples"]==digest(canonical([run["builds"],rows])),"different cost samples")
        require(rows.keys()==plan.STUDIES.keys(),"missing group")
        for name,values in rows.items():
            keys = [k for _,k in plan.STUDIES[name].programs()]
            for (key,peers,sizes),expected in zip(values,memory.plan(seed,keys),strict=True):
                require((key,peers)==expected and len(peers)==len(sizes),"different sampling order")
                for before,after in sizes:
                    memory.size_check(before)
                    memory.size_check(after)
        estimates.append(timing(run))
    return estimates


def load(path=plan.DEST/"costs.xz"):
    with lzma.open(path,"rb") as stream:
        raw = stream.read(1<<23)
    require(len(raw)<1<<23,"excess cost data")
    data = json.loads(raw)
    return data,replay(data)


def measure(work,prepared,prior,current,cpu):
    require(cpu in os.sched_getaffinity(0),"choose an available CPU")
    work.mkdir()
    (work/"task.kn").write_text(windows.source("Kern","prepared"))
    paths = {k:prepared/k/"program" for k in plan.IMAGES}
    require({k:digest(p.read_bytes()) for k,p in paths.items()}==plan.IMAGES,"different memory programs")
    originals = {}
    for name,source in zip(COMPILERS,(prior,current),strict=True):
        target = work/name
        target.write_bytes(source.read_bytes())
        target.chmod(0o700)
        stripped = work/"stripped"
        subprocess.run(["objcopy","--strip-debug",target,stripped],check=True)
        require(digest(stripped.read_bytes())==COMPILERS[name],"changed compiler")
        originals[name] = digest(target.read_bytes())
    data = dict(pins=pins(),originals=originals,runs=[collect(work,paths,cpu,seed) for seed in SEEDS])
    path = work/"costs.xz"
    with lzma.open(path,"xb",preset=2) as out:
        out.write(canonical(data))
    return path


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--collect",nargs=4,type=Path,metavar=("WORK","PREPARED","PRIOR","CURRENT"))
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    path = measure(*(p.resolve() for p in args.collect),args.cpu) if args.collect else plan.DEST/"costs.xz"
    print(json.dumps(load(path)[1],indent=2))
