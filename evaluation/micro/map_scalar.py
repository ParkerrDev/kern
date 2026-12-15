"""Compare changes to scalar probes and checked expression lowering."""
import argparse
from functools import cache
from itertools import product
import json
from pathlib import Path
import shutil
import subprocess

from . import ROOT, bulk, canonical, digest, images, map_spans, scalar_slots, single_search
from ..contract import require

ARCHIVE = ROOT/"history/map_scalar"
BASE = "7bfb9aece35d91ccff877c06a7cc38879dac80a16ba0f0017159372069e660e3"
TARGET = "b2fbee43bd5cd556fdff0d1ec310d9d0a2d6a4cfc3c2ea3851d1b43e6be17e5e"
PROBE = ("native/task/runtime.s",)
LOWER = ("src/task_expr.s","src/task_native.s","src/task_word.s")
COMPILERS = {"Prior":(),"Probe":PROBE,"Lower":LOWER,"Slop":PROBE+LOWER}
PEERS = ("Clang","GCC","Rust")
GROUPS = {
    "parts":(("Slop","Prior","Check","Lower","Probe"),(2279141,5248723)),
    "peers":(("Slop","Prior",*PEERS),(7007213,8711009)),
}
EXTRA = ("3","4","5","16","31","33")


@cache
def cases():
    result = dict(map_spans.cases())
    for label in EXTRA:
        payload = map_spans.collision_case(label)
        for mode in images.MODES:
            result[mode,label] = payload
    for (mode,label),pair in scalar_slots.cases("operations").items():
        if label.startswith("hash_map_lookup-"):
            require(pair==result[mode,label.split("-")[1]],"different map baseline")
        else:
            result[mode,label] = pair
    return result


def sources(folder):
    files = {str(f.relative_to(folder)):digest(f.read_bytes()) for d in ("src","native")
             for f in (folder/d).rglob("*") if f.suffix in (".s",".inc")}
    files["Makefile"] = digest((folder/"Makefile").read_bytes())
    return files


def build(root,prior,candidate):
    root.mkdir(parents=True)
    baseline = sources(prior)
    require(digest(canonical(baseline))==BASE,"use the pinned compiler sources")
    for name,changes in COMPILERS.items():
        target = root/name
        for f in baseline:
            (target/f).parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile((candidate if f in changes else prior)/f,target/f)
        if name=="Slop":
            require(digest(canonical(sources(target)))==TARGET,"use the study revision")
        subprocess.run(["make","-j1","slop-cross"],cwd=target,timeout=90,check=True)
    for mode in images.MODES:
        for name in PEERS:
            images.build(root,mode,name)
        for name in COMPILERS:
            tool = root/name/"slop-cross"
            out = images.build(root,mode,"Kern",compiler=tool)
            out.parent.rename(root/mode/name)
        shutil.copytree(root/mode/"Slop",root/mode/"Check")
        path = root/mode/"batch"
        path.mkdir()
        source = path/"kernels.kn"
        source.write_text(bulk.source())
        source.write_text(images.source_text(source,mode))
        subprocess.run([root/"Slop/slop-cross","build",source,*images.KERN,"-o",path/"program"],
                       check=True,timeout=30)


def describe(root):
    earlier = json.loads((map_spans.ARCHIVE/"programs.json").read_bytes())["inputs"]
    compilers = {}
    prior = sources(root/"Prior")
    final = sources(root/"Slop")
    require(digest(canonical(prior))==BASE and digest(canonical(final))==TARGET,"compiler drift")
    for name,changes in COMPILERS.items():
        files = prior | {f:final[f] for f in changes}
        require(files==sources(root/name),"wrong input combination")
        compiler = (root/name/"slop-cross").read_bytes()
        compilers[name] = dict(sources=digest(canonical(files)),image=digest(compiler),bytes=len(compiler))
    programs = {}
    for mode,name in product(images.MODES,(*COMPILERS,*PEERS,"Check","batch")):
        folder = root/mode/name
        old = name if name in PEERS else "Reader" if name=="batch" else "Scalar"
        ref = earlier["programs"][mode+"/"+old]
        source = images.SOURCES[name if name in PEERS else "Kern"].name
        raw = (folder/"program").read_bytes()
        info = dict(image=digest(raw),source=digest((folder/source).read_bytes()),bytes=len(raw))
        require(info["source"]==ref["source"],"different task")
        if name in (*PEERS,"Prior","batch"):
            require(info==ref,"changed baseline or batch image")
        programs[mode+"/"+name] = info
    for mode in images.MODES:
        require(programs[mode+"/Check"]==programs[mode+"/Slop"],"control differs")
    return dict(programs=programs,compilers=compilers,tools=images.tool_info(root/"Slop/slop-cross"),
                modules={f:digest((ROOT/f).read_bytes()) for f in
                    ("map_scalar.py","map_spans.py","scalar_slots.py","two_fields.py","measure.py","images.py")},
                blocks=map_spans.BLOCKS,
                cases={k:[digest(v.packet),digest(a)] for (_,k),(v,a) in cases().items()})


def run(root,cpu):
    meta = describe(root)
    # The shared runner uses its historical name for the first program.
    aliases = {m+"/Kern":meta["programs"][m+"/Slop"] for m in images.MODES}
    inputs = dict(meta,programs=meta["programs"] | aliases)
    for key,(names,seeds) in GROUPS.items():
        print(key,flush=True)
        group = root/key
        if cpu is not None:
            for mode,name in product(images.MODES,names):
                path = group/mode/("Kern" if name=="Slop" else name)
                path.mkdir(parents=True)
                shutil.copy(root/mode/name/"program",path/"program")
        with map_spans.schedule(names):
            if cpu is not None:
                scalar_slots.collect(group,cases(),seeds,inputs,cpu,False)
            single_search.run(group,cases(),seeds,inputs,None)
        require(describe(root)==meta,"changed study inputs")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work",type=Path)
    cli.add_argument("--prior",type=Path)
    cli.add_argument("--candidate",type=Path,default=images.PROJECT)
    cli.add_argument("--collect",type=int,metavar="CPU")
    args = cli.parse_args()
    root = args.work.resolve()
    if args.collect is not None:
        require(args.prior,"provide baseline sources")
        build(root,args.prior.resolve(),args.candidate.resolve())
    run(root,args.collect)
