"""Rebuild and time the scalar and batch map callers with both x86-64 writers."""
import argparse
from contextlib import contextmanager
from functools import cache
from itertools import product
import json
from pathlib import Path
import random
import shutil
from struct import pack
import subprocess
import tempfile

from . import ROOT, bulk, canonical, digest, generate, images, map_paths, map_stride, oracle
from . import scalar_slots, two_fields
from .map_scalar import PEERS, sources
from ..contract import require

ARCHIVE = ROOT/"history/map_writer"
BASE = map_stride.TARGET
TARGET = "130cf76c2ee28fda54e79a41dbff89f77e338ff88f44fa131b41fa335ab9958e"
RUNTIME = map_stride.RUNTIME
TOOLS = ("Prior","Slop")
CALLERS = {"Slop":("Prior","Check"),"Batch":("Earlier","Twin")}
BUILDS = ("Slop","Prior","Check","Batch","Earlier","Twin")
NAMES = (*BUILDS,*PEERS)
GROUPS = {
    "scalar":(("Slop","Prior","Check","Clang"),(40301963,41875141)),
    "batch":(("Batch","Earlier","Twin","Clang"),(43571837,45710147)),
    "scalar-peers":(("Slop","Check","GCC","Rust"),(47206583,49715173)),
    "batch-peers":(("Batch","Twin","GCC","Rust"),(51371821,53965219)),
}
BLOCKS = 72
EXTRA = ("tag-first","tag-last","late-even","late-odd","edge-eight","edge-nine")


def fresh(label):
    """Exercise both lanes, updates, the first displacement and a physical wrap."""
    rng = random.Random(7094187)
    raw = bytearray(b"pad" if label=="late-odd" else b"")
    offset = len(raw)
    rows = 65536-int(bool(offset))
    capacity = 131072
    table = {}
    queries = []
    for i in range(rows):
        if label.startswith("tag-"):
            pair = (0,capacity) if label=="tag-first" else (capacity,0)
            k = pair[i%2] if i%4<2 else (i%4096)+2
            a,b = pair[i%2],pair[1-i%2]
        elif label.startswith("late-"):
            boundary = 32768+(label=="late-odd")
            k = (i%2048)*32 if i<boundary else ((i-boundary)%16)*32+capacity
            a,b = (i%2048)*32,capacity+(i%32)*32
        else:
            require(label in ("edge-eight","edge-nine"),"unknown map case")
            width = 8 if label=="edge-eight" else 9
            k = capacity-width+i%(width+2)*capacity
            a,b = k,capacity-width+16*capacity
        v = 0 if k==0 and i%8<4 else rng.getrandbits(32)
        if rng.getrandbits(1):
            a,b = b,a
        table[k] = v
        raw.extend(pack("<IIII",k,v,a,b))
        queries.extend((a,b))
    vector = generate.vector(label,"hash_map_lookup",raw,offset=offset)
    expected = b"\0"+b"".join(pack("<BI",q in table,table.get(q,0)) for q in queries)
    require(expected==oracle.answer(vector.operation,vector.packet),"independent map answer disagrees")
    return vector,expected


@cache
def cases():
    extra = {k:fresh(k) for k in EXTRA}
    return map_stride.cases() | {(m,k):pair for m in images.MODES for k,pair in extra.items()}


def tool(name):
    return "Prior" if name in ("Prior","Earlier") else "Slop"


def build(root,prior,candidate):
    base = sources(prior)
    require(digest(canonical(base))==BASE,"use the published prior sources")
    root.mkdir(parents=True)
    for name in TOOLS:
        work = root/name
        for f in base:
            (work/f).parent.mkdir(exist_ok=True,parents=True)
            source = candidate if name=="Slop" and f==RUNTIME else prior
            shutil.copyfile(source/f,work/f)
        require(digest(canonical(sources(work)))==(TARGET if name=="Slop" else BASE),"unexpected compiler source")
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
            task = source if name in ("Batch","Twin","Earlier") else images.SOURCES["Kern"]
            src.write_text(images.source_text(task,mode))
            compiler = root/tool(name)/"slop-cross"
            out = dest/"program"
            subprocess.run([compiler,"build",src,*images.KERN,"-o",out],check=True,timeout=30)
            subprocess.run([compiler,"audit",out],capture_output=True,check=True,timeout=30)


def describe(root):
    baseline = sources(root/"Prior")
    target = sources(root/"Slop")
    require(digest(canonical(baseline))==BASE and digest(canonical(target))==TARGET and
            target==baseline|{RUNTIME:target[RUNTIME]},"changed compiler sources")
    compilers,programs = {},{}
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        for name in TOOLS:
            image = root/name/"slop-cross"
            out = Path(tmp)/"image"
            subprocess.run(["objcopy","--strip-debug",image,out],check=True,timeout=30)
            compilers[name] = dict(image=digest(image.read_bytes()),normalized=digest(out.read_bytes()),
                                   bytes=image.stat().st_size,sources=digest(canonical(sources(root/name))))
    for mode,name in product(images.MODES,NAMES):
        dest = root/mode/name
        raw = (dest/"program").read_bytes()
        src = images.SOURCES[name if name in PEERS else "Kern"].name
        programs[mode+"/"+name] = dict(source=digest((dest/src).read_bytes()),bytes=len(raw),image=digest(raw))
    check_programs(programs)
    return dict(programs=programs,compilers=compilers,tools=images.tool_info(root/"Slop/slop-cross"),
                modules={f:digest((ROOT/f).read_bytes()) for f in
                         ("map_writer.py","map_stride.py","map_paths.py","bulk.py","scalar_slots.py",
                          "two_fields.py","measure.py","images.py","bounded_replay.py")},
                blocks=BLOCKS,cases={k:[digest(v.packet),digest(a)] for (_,k),(v,a) in cases().items()})


def check_programs(programs):
    previous = json.loads((map_stride.ARCHIVE/"programs.json").read_bytes())["inputs"]["programs"]
    require(programs.keys()=={m+"/"+n for m in images.MODES for n in NAMES},"unexpected inventory")
    for mode in images.MODES:
        p = mode+"/"
        row = {n:programs[p+n] for n in NAMES}
        for name in ("Prior","Earlier",*PEERS):
            old = {"Prior":"Scalar","Earlier":"Slop"}.get(name,name)
            require(row[name]==previous[p+old],"changed program baseline")
        for name,(prior,copy) in CALLERS.items():
            require(row[name]==row[copy] and row[name]["source"]==row[prior]["source"] and
                    row[name]["image"]!=row[prior]["image"],"wrong control or source")


@contextmanager
def schedule(names):
    before = two_fields.BLOCKS
    try:
        with map_paths.group_names(("Kern",*names[1:])):
            two_fields.BLOCKS = BLOCKS
            yield
    finally:
        two_fields.BLOCKS = before


def inputs(meta,caller):
    extra = {m+"/Kern":meta["programs"][m+"/"+caller] for m in images.MODES}
    return dict(meta,programs=meta["programs"] | extra)


def collect(root,cpu):
    meta = describe(root)
    for group,(names,seeds) in GROUPS.items():
        path = root/group
        print(group,flush=True)
        for mode,name in product(images.MODES,names):
            dest = path/mode/("Kern" if name==names[0] else name)
            dest.mkdir(parents=True)
            shutil.copy(root/mode/name/"program",dest/"program")
        with schedule(names):
            scalar_slots.collect(path,cases(),seeds,inputs(meta,names[0]),cpu,False)
        require(meta==describe(root),"measurement inputs changed")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work",type=Path)
    cli.add_argument("--prior",type=Path,required=True)
    cli.add_argument("--candidate",type=Path,default=images.PROJECT)
    cli.add_argument("--collect",type=int,metavar="CPU")
    args = cli.parse_args()
    root = args.work.resolve()
    build(root,args.prior.resolve(),args.candidate.resolve())
    describe(root)
    if args.collect is not None:
        collect(root,args.collect)
