"""Measure x86-64 probe pairs and frame high-word loads with matched control programs."""
import argparse
from functools import cache
from itertools import product
import json
from pathlib import Path
import shutil
import subprocess

from . import ROOT, bulk, canonical, digest, images, map_scalar, map_spans, scalar_slots, single_search
from .map_scalar import PEERS, sources
from ..contract import require

ARCHIVE = ROOT/"history/map_pairs"
BASE = "6c860250c95d8512f17a23659239596d232d9688d63b251207c634c03c47962c"
TARGET = "6552340583c7fb7e3e912999cddb190db544a9076e4ee0b399277578d3aa3e94"
PAIR = ("native/task/runtime.s",)
HIGH = ("src/task_expr.s",)
COMPILERS = {"Prior":(),"Pair":PAIR,"High":HIGH,"Slop":PAIR+HIGH,"Earlier":()}
GROUPS = {
    "parts":(("Slop","Prior","Check","Pair","High"),(9137299,10685257)),
    "peers":(("Slop","Earlier",*PEERS),(12474131,14506187)),
    "bases":(("Slop","Prior","Earlier"),(16368529,18756317)),
}
EXTRA = ("6","30","32","34","63","65")


@cache
def cases():
    result = dict(map_scalar.cases())
    for label in EXTRA:
        payload = map_spans.collision_case(label)
        for mode in images.MODES:
            result[mode,label] = payload
    return result


def build(root,prior,earlier,candidate):
    root.mkdir(parents=True)
    for name,changes in COMPILERS.items():
        target = root/name
        base = earlier if name=="Earlier" else prior
        files = sources(base)
        expected = map_scalar.BASE if name=="Earlier" else BASE
        require(digest(canonical(files))==expected,"unexpected source tree")
        for file in files:
            (target/file).parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile((candidate if file in changes else base)/file,target/file)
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
    previous = json.loads((map_scalar.ARCHIVE/"programs.json").read_bytes())["inputs"]
    compilers = {}
    prior = sources(root/"Prior")
    final = sources(root/"Slop")
    require(digest(canonical(prior))==BASE and digest(canonical(final))==TARGET,"compiler drift")
    for name,changes in COMPILERS.items():
        files = sources(root/name)
        if name=="Earlier":
            require(digest(canonical(files))==map_scalar.BASE,"different earlier compiler")
        else:
            require(files==prior | {f:final[f] for f in changes},"wrong input combination")
        compiler = (root/name/"slop-cross").read_bytes()
        compilers[name] = dict(sources=digest(canonical(files)),image=digest(compiler),bytes=len(compiler))
    programs = {}
    for mode,name in product(images.MODES,(*COMPILERS,*PEERS,"Check","batch")):
        folder = root/mode/name
        old = name if name in (*PEERS,"batch") else {"Earlier":"Prior"}.get(name,"Slop")
        ref = previous["programs"][mode+"/"+old]
        source = images.SOURCES[name if name in PEERS else "Kern"].name
        raw = (folder/"program").read_bytes()
        info = dict(image=digest(raw),source=digest((folder/source).read_bytes()),bytes=len(raw))
        require(info["source"]==ref["source"],"different task")
        if name in (*PEERS,"Prior","Earlier","batch"):
            require(info==ref,"changed reference program")
        programs[mode+"/"+name] = info
    for mode in images.MODES:
        require(programs[mode+"/Check"]==programs[mode+"/Slop"],"control differs")
    return dict(programs=programs,compilers=compilers,tools=images.tool_info(root/"Slop/slop-cross"),
                modules={f:digest((ROOT/f).read_bytes()) for f in
                    ("map_pairs.py","map_scalar.py","map_spans.py","scalar_slots.py","two_fields.py",
                     "measure.py","images.py","single_search.py")},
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
    cli.add_argument("--earlier",type=Path)
    cli.add_argument("--candidate",type=Path,default=images.PROJECT)
    cli.add_argument("--collect",type=int,metavar="CPU")
    args = cli.parse_args()
    root = args.work.resolve()
    if args.collect is not None:
        require(args.prior and args.earlier,"provide both baseline source trees")
        build(root,args.prior.resolve(),args.earlier.resolve(),args.candidate.resolve())
    run(root,args.collect)
