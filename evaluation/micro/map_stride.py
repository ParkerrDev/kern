"""Measure the direct strided pair reader on Linux x86-64."""
import argparse
from functools import cache
from itertools import product
import json
from pathlib import Path
import random
import shutil
from struct import pack
import subprocess

from . import ROOT, bulk, canonical, digest, generate, images, map_pairs, map_spans, oracle
from . import scalar_slots, single_search
from .map_scalar import PEERS, sources
from ..contract import require

ARCHIVE = ROOT/"history/map_stride"
BASE = "d0af7563025a87b96c72823a8843c6d671b1bd879bed97c6d6848a27f77e2635"
TARGET = "1ef1615353df6f1f93d0e5e253c9156ce837860024d92285c6526bdcc00eeb5e"
RUNTIME = "native/task/runtime.s"
TOOLS = ("Prior","Flat","Slop")
BUILDS = (*TOOLS,"Scalar","Check")
NAMES = (*BUILDS,*PEERS)
GROUPS = {
    "readers":(("Slop","Prior","Check","Flat","Scalar"),(26517859,29444321)),
    "peers":(("Slop","Clang","GCC","Rust","Check"),(31789981,36590797)),
}
EXTRA = ("repeat","vary","leading","absent","changed","offset")


def fresh(label):
    """Keep repeated queries independent of repeated insertions and zero values."""
    rng = random.Random(7037781)
    raw = bytearray(b"pad" if label=="offset" else b"")
    offset = len(raw)
    rows = 65536-int(bool(offset))
    table = {}
    queries = []
    for i in range(rows):
        key = (i*71)%4096
        if label=="absent":
            key += 1
        value = rng.getrandbits(32)
        raw.extend(pack("<II",key,value))
        table[key] = value
        if label=="repeat":
            a,b = 29,71
        elif label=="vary":
            a,b = (0,i%4096) if i%2 else (i%4096,0)
        elif label=="leading":
            a,b = (65001,65002) if i<rows-3 else (0,71)
        elif label=="absent":
            a,b = 0,131072
        elif label=="changed":
            a,b = (i//13)%4096,9 if i%17 else 0
        else:
            require(label=="offset","unknown input")
            a,b = (i//5)%4096,0x80000007
        raw.extend(pack("<II",a,b))
        queries.extend((a,b))
    vector = generate.vector(label,"hash_map_lookup",raw,offset=offset)
    expected = b"\0"+b"".join(pack("<BI",q in table,table.get(q,0)) for q in queries)
    require(expected==oracle.answer(vector.operation,vector.packet),"map reference disagreement")
    return vector,expected


@cache
def cases():
    pairs = {k:fresh(k) for k in EXTRA}
    return map_pairs.cases() | {(mode,k):v for k,v in pairs.items() for mode in images.MODES}


def flat(text):
    return images.insert(text,"    mov ecx,[rdi+rax*8+20]\n    mov eax,[rdi+rax*8+16]",
                         "    mov rax,[rdi+rax*8+16]\n    mov rcx,rax\n    shr rcx,32")


def tool(name):
    return name if name in TOOLS else "Slop"


def build(root,prior,candidate):
    base = sources(prior)
    require(digest(canonical(base))==BASE,"use the published prior sources")
    root.mkdir(parents=True)
    for name in TOOLS:
        work = root/name
        for f in base:
            (work/f).parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(prior/f,work/f)
        if name!="Prior":
            text = (candidate/RUNTIME).read_text()
            (work/RUNTIME).write_text(flat(text) if name=="Flat" else text)
        if name=="Slop":
            require(digest(canonical(sources(work)))==TARGET,"use the study revision")
        subprocess.run(["make","-j1","slop-cross"],cwd=work,check=True,timeout=90)
    source = root/"batch.kn"
    source.write_text(bulk.source())
    for mode in images.MODES:
        for peer in PEERS:
            images.build(root,mode,peer)
        for name in BUILDS:
            dest = root/mode/name
            dest.mkdir()
            src = dest/"kernels.kn"
            src.write_text(images.source_text(images.SOURCES["Kern"] if name=="Scalar" else source,mode))
            compiler = root/tool(name)/"slop-cross"
            out = dest/"program"
            subprocess.run([compiler,"build",src,*images.KERN,"-o",out],check=True,timeout=30)
            subprocess.run([compiler,"audit",out],capture_output=True,check=True,timeout=30)


def describe(root):
    baseline = sources(root/"Prior")
    require(digest(canonical(baseline))==BASE,"changed prior")
    target = sources(root/"Slop")
    require(digest(canonical(target))==TARGET,"changed candidate")
    require(target==baseline|{RUNTIME:target[RUNTIME]},"unrelated compiler change")
    text = (root/"Slop"/RUNTIME).read_text()
    require(sources(root/"Flat")==baseline|{RUNTIME:digest(flat(text).encode())},"wrong intermediate")
    previous = json.loads((map_pairs.ARCHIVE/"programs.json").read_bytes())["inputs"]["programs"]
    programs,compilers = {},{}
    for name in TOOLS:
        raw = (root/name/"slop-cross").read_bytes()
        compilers[name] = dict(sources=digest(canonical(sources(root/name))),image=digest(raw),bytes=len(raw))
    for mode,name in product(images.MODES,NAMES):
        dest = root/mode/name
        raw = (dest/"program").read_bytes()
        src = images.SOURCES[name if name in PEERS else "Kern"].name
        info = dict(source=digest((dest/src).read_bytes()),bytes=len(raw),image=digest(raw))
        before = name if name in PEERS else ("Slop" if name=="Scalar" else "batch")
        ref = previous[mode+"/"+before]
        require(info["source"]==ref["source"],"task drift")
        if name in (*PEERS,"Scalar","Prior"):
            require(info==ref,"reference image drift")
        programs[mode+"/"+name] = info
    for mode in images.MODES:
        require(programs[mode+"/Slop"]==programs[mode+"/Check"],"different copy")
    return dict(programs=programs,compilers=compilers,tools=images.tool_info(root/"Slop/slop-cross"),
                modules={f:digest((ROOT/f).read_bytes()) for f in
                         ("map_stride.py","map_pairs.py","map_scalar.py","map_spans.py","bulk.py","scalar_slots.py",
                          "two_fields.py","measure.py","images.py","single_search.py")},
                blocks=map_spans.BLOCKS,
                cases={k:[digest(v.packet),digest(a)] for (_,k),(v,a) in cases().items()})


def run(root,cpu):
    meta = describe(root)
    aliases = {m+"/Kern":meta["programs"][m+"/Slop"] for m in images.MODES}
    inputs = dict(meta,programs=meta["programs"] | aliases)
    for group,(names,seeds) in GROUPS.items():
        print(group,flush=True)
        path = root/group
        if cpu is not None:
            for mode,name in product(images.MODES,names):
                dest = path/mode/("Kern" if name=="Slop" else name)
                dest.mkdir(parents=True)
                shutil.copy(root/mode/name/"program",dest/"program")
        with map_spans.schedule(names):
            if cpu is not None:
                scalar_slots.collect(path,cases(),seeds,inputs,cpu,False)
            single_search.run(path,cases(),seeds,inputs,None)
        require(meta==describe(root),"changed inputs")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work",type=Path)
    cli.add_argument("--prior",type=Path)
    cli.add_argument("--candidate",type=Path,default=images.PROJECT)
    cli.add_argument("--collect",type=int,metavar="CPU")
    args = cli.parse_args()
    root = args.work.resolve()
    if args.collect is not None:
        require(args.prior,"provide the baseline")
        build(root,args.prior.resolve(),args.candidate.resolve())
    run(root,args.collect)
