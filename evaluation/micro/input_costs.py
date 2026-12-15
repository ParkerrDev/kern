"""Separate compiler timings and resident memory samples for the input study."""
import argparse
from itertools import permutations
import json
import lzma
import os
from pathlib import Path
import random
import subprocess
from time import monotonic_ns

from . import ROOT, canonical, digest, images, input_pages as plan
from . import marker_memory as memory, two_fields, window_comparisons as windows
from ..contract import require
from ..observe import Capture
from ..observe.report import audit

DEST = ROOT/"history/input_pages"
SEEDS = (21987071,30567241)
# Debug information embeds the absolute build directory. Check the
# executable without that information, then time the original file.
STRIPPED = {
    "Prior":"3661014fb8c9d46a64220871fda7e3800ad4a96cc5bc7049da083748a20a0eb5",
    "Full":"c21816b6a2a61e7c74f258d0c99a0eea0221261c6bff5b7f3ccf62f596e861f8",
    "Seek":"17a8af32ba63f4a19e5bb4a56a467173efb7a5c02a32d0548059effab7192ec3",
}


def orders(seed):
    rng = random.Random(seed)
    group = list(permutations(STRIPPED))
    yield from rng.sample(group,len(group))
    for _ in range(two_fields.BLOCKS//len(group)):
        yield from rng.sample(group,len(group))


def builds(work,seed):
    rows = []
    output = work/"program"
    for order in orders(seed):
        block = []
        for key in order:
            cmd = [work/key,"build","task.kn",*images.KERN,"-o","program"]
            output.unlink(missing_ok=True)
            start = monotonic_ns()
            subprocess.run(cmd,cwd=work,env={"LC_ALL":"C"},check=True,capture_output=True)
            elapsed = monotonic_ns()-start
            data = digest(output.read_bytes())
            expected = plan.IMAGES["Prior" if key=="Prior" else "Kern"]
            require(data==expected,"different generated code")
            block.append([key,elapsed,data])
        rows.append(block)
    return rows


def setup(work,compilers,prepared):
    work.mkdir()
    (work/"task.kn").write_text(windows.source("Kern","prepared"))
    paths = {k:prepared/k/"program" for k in plan.IMAGES}
    require({k:digest(p.read_bytes()) for k,p in paths.items()}==plan.IMAGES,"different memory programs")
    info = {}
    for key,path in zip(STRIPPED,compilers,strict=True):
        target = work/key
        target.write_bytes(path.read_bytes())
        target.chmod(0o700)
        stripped = work/"stripped"
        subprocess.run(["objcopy","--strip-debug",target,stripped],check=True)
        require(digest(stripped.read_bytes())==STRIPPED[key],"different "+key+" compiler")
        info[key] = dict(size=target.stat().st_size,sha256=digest(target.read_bytes()))
    return paths,info


def observation(work,paths,cpu,seed):
    host = work/f"host-{seed}.json"
    saved = os.sched_getaffinity(0)
    rows = {}
    with Capture(host,exclude=[cpu]) as capture:
        try:
            os.sched_setaffinity(0,{cpu})
            with capture.trial("build","window",0):
                timing = builds(work,seed)
            for i,(name,study) in enumerate(plan.STUDIES.items()):
                cases = {k:v for (_,k),v in study.programs().items()}
                with capture.trial("memory",name,i):
                    rows[name] = [[k,order,[memory.trial(paths[p],*cases[k]) for p in order]]
                                  for k,order in memory.plan(seed,cases)]
        finally:
            os.sched_setaffinity(0,saved)
        stamp = dict(seed=seed,cpu=cpu,samples=digest(canonical([timing,rows])))
        capture.metadata.update(stamp)
    report = audit(host)
    require(report["metadata"]==stamp,"different host capture")
    brief = {k:report[k] for k in ("metrics","gaps","risks","trace_sha256","samples")}
    brief["observer_cpus"] = report["observer"]["affinity"]
    return dict(stamp=stamp,host=brief,builds=timing,rows=rows)


def compiler_times(run):
    groups = {}
    for i,(block,order) in enumerate(zip(run["builds"],orders(run["stamp"]["seed"]),strict=True)):
        require([k for k,_,_ in block]==list(order),"different build order")
        times = {}
        for key,t,image in block:
            require(type(t) is int and t>0,"invalid build duration")
            require(image==plan.IMAGES["Prior" if key=="Prior" else "Kern"],"different build output")
            times[key] = t
        if i<6:
            continue
        for a,b in (("Seek","Prior"),("Full","Prior"),("Seek","Full")):
            groups.setdefault(("build",a,b),[]).append((times[a],times[b],order.index(a)<order.index(b)))
    return two_fields.estimate(groups,run["stamp"]["seed"])


def replay(data):
    require(data["programs"]==plan.IMAGES and data["stripped"]==STRIPPED,"different binaries")
    require(data["runner"]==digest(Path(__file__).read_bytes()),"different cost runner")
    require(data["launcher"]==digest(Path(memory.__file__).read_bytes()),"different launcher")
    for seed,run in zip(SEEDS,data["runs"],strict=True):
        stamp,host,rows = run["stamp"],run["host"],run["rows"]
        require(stamp["seed"]==seed and stamp["cpu"] not in host["observer_cpus"],"different host")
        require(stamp["samples"]==digest(canonical([run["builds"],rows])),"different cost samples")
        require(rows.keys()==plan.STUDIES.keys(),"different memory inputs")
        for name,group in rows.items():
            keys = [k for _,k in plan.STUDIES[name].programs()]
            for (key,peers,values),order in zip(group,memory.plan(seed,keys),strict=True):
                require((key,peers)==order and len(values)==len(peers),"different memory order")
                for start,end in values:
                    memory.size_check(start)
                    memory.size_check(end)
    return [compiler_times(run) for run in data["runs"]]


def load(path=DEST/"costs.xz"):
    with lzma.open(path,"rb") as stream:
        raw = stream.read(2**21)
    require(len(raw)<2**21,"excess cost data")
    data = json.loads(raw)
    return data,replay(data)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--collect",type=Path,nargs=5,metavar=("WORK","PREPARED","PRIOR","FULL","SEEK"))
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    path = DEST/"costs.xz"
    if args.collect:
        require(args.cpu in os.sched_getaffinity(0),"choose an available CPU")
        work,prepared,*compilers = [p.resolve() for p in args.collect]
        paths,info = setup(work,compilers,prepared)
        result = dict(programs=plan.IMAGES,stripped=STRIPPED,compilers=info,
                      runner=digest(Path(__file__).read_bytes()),launcher=digest(Path(memory.__file__).read_bytes()),
                      runs=[observation(work,paths,args.cpu,seed) for seed in SEEDS])
        replay(result)
        path = work/path.name
        with lzma.open(path,"xb",preset=2) as out:
            out.write(canonical(result))
    print(json.dumps(load(path)[1],indent=2))
