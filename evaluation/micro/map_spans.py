"""Compare the scalar and batch paths through the same x86-64 map runtime."""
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

from . import ROOT, digest, generate, images, map_paths, oracle, scalar_slots, single_search, two_fields
from ..contract import require

ARCHIVE = ROOT/"history/map_spans"
BLOCKS = 120
EXTRA = ("sparse","random","wrap","2","8","64","7","9","15","17")
TARGET = "c4f204c2d8a10f5f5ef461ecd4d15b90bdd5346e35611ead5e57ffe4b055002f"
GROUPS = {
    "batch": (("Batch","Bulk","Combined","Vector","Copy"),(14871171,29190611)),
    "scalar": (("Single","Scalar","Twin"),(35729063,51488617)),
    "batch-peers": (("Batch","Clang","GCC","Rust"),(67191347,74292037)),
    "scalar-peers": (("Single","Clang","GCC","Rust"),(83506247,94909277)),
}
ALIAS = {"Combined":"Kern","Batch":"Bulk","Copy":"Bulk","Vector":"Bulk","Single":"Scalar","Twin":"Scalar"}


def collision_case(kind,rows=65536):
    rng = random.Random(5749021)
    cap = 2*rows
    if kind=="sparse":
        keys = list(range(0,cap,2))
        keys[-1] = cap
    elif kind=="random":
        keys = rng.sample(range(2**31),rows)
    else:
        run = 32 if kind=="wrap" else int(kind)
        shift = cap-3 if kind=="wrap" else 0
        keys = [((shift+2*run*(i//run))%cap)+(i%run)*cap for i in range(rows)]
    rng.shuffle(keys)
    stream = bytearray()
    table = {}
    queries = []
    for k in keys:
        v = rng.getrandbits(32)
        table[k] = v
        a = rng.choice(keys)
        b = rng.choice(keys) | 2**31
        if rng.randrange(2):
            a,b = b,a
        stream.extend(pack("<IIII",k,v,a,b))
        queries.extend((a,b))
    vector = generate.vector(kind,"hash_map_lookup",stream)
    output = b"\x00"+b"".join(pack("<BI",k in table,table.get(k,0)) for k in queries)
    require(output==oracle.answer(vector.operation,vector.packet),"bad map reference output")
    return vector,output


@cache
def cases():
    earlier = map_paths.cases()
    extra = {kind:collision_case(kind) for kind in EXTRA}
    return earlier | {(mode,k):v for mode in images.MODES for k,v in extra.items()}


def variant(prior,target,vector):
    # Build a private copy from the same inputs as the previous study.
    for file in map_paths.sources(prior):
        (target/file).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(prior/file,target/file)
    runtime = target/map_paths.RUNTIME
    text = (images.PROJECT/map_paths.RUNTIME).read_text()
    require(digest(text.encode())==TARGET,"expected runtime from the study revision")
    if vector:
        start = text.index(".Lquery_slot:\n")
        stop = text.index("    movd xmm2,edx",start)
        code = text[start:stop]+"    jmp .Lquery_check\n"
        text = text[:start]+text[stop:]
        text = images.insert(text,"    jne .Lquery_slot\n","    je .Lquery_wrap\n"+code+".Lquery_wrap:\n")
    runtime.write_text(text)
    subprocess.run(["make","-j1","slop-cross"],cwd=target,check=True,timeout=90)


def build(root,prior):
    original = root/"original"
    map_paths.build(original,prior)
    for name in ("Batch","Vector"):
        variant(prior,root/name,name=="Vector")
    for mode in images.MODES:
        for name in ("Batch","Vector","Single"):
            folder = root/mode/name
            folder.mkdir(parents=True)
            src = folder/"kernels.kn"
            shutil.copyfile(original/mode/ALIAS[name]/src.name,src)
            tool = root/("Vector" if name=="Vector" else "Batch")/"slop-cross"
            path = folder/"program"
            subprocess.run([tool,"build",src,*images.KERN,"-o",path],check=True,timeout=30)
            subprocess.run([tool,"audit",path],capture_output=True,check=True,timeout=30)
        for target,source in (("Copy","Batch"),("Twin","Single")):
            shutil.copytree(root/mode/source,root/mode/target)


def binary(root,mode,name):
    src = root/mode/name if name in ("Batch","Single","Vector","Copy","Twin") else (
        root/"original"/mode/ALIAS.get(name,name))
    return src/"program"


def describe(root):
    old = map_paths.describe(root/"original")
    pinned = json.loads((map_paths.ARCHIVE/"programs.json").read_bytes())["inputs"]
    require(old["programs"]==pinned["programs"],"different comparison binaries")
    programs = {}
    names = sorted({n for group,_ in GROUPS.values() for n in group})
    for mode,name in product(images.MODES,names):
        key = mode+"/"+name
        path = binary(root,mode,name)
        record = old["programs"][mode+"/"+ALIAS.get(name,name)]
        if name in ("Batch","Single","Vector","Copy","Twin"):
            src = path.with_name("kernels.kn")
            require(digest(src.read_bytes())==record["source"],"different source")
        raw = path.read_bytes()
        programs[key] = dict(record,bytes=len(raw),image=digest(raw))
    for mode in images.MODES:
        for n,t in (("Copy","Batch"),("Twin","Single")):
            require(programs[mode+"/"+n]==programs[mode+"/"+t],"changed control")
    return dict(programs=programs,cases={k:[digest(v.packet),digest(out)] for (_,k),(v,out) in cases().items()},
                tools=old["tools"],compiler=old["compiler"],blocks=BLOCKS,
                versions={n:[digest((root/n/k).read_bytes()) for k in (map_paths.RUNTIME,"slop-cross")]
                          for n in ("Batch","Vector")},
                study=digest(Path(__file__).read_bytes()),modules=old["modules"])


@contextmanager
def schedule(names):
    blocks = two_fields.BLOCKS
    try:
        with map_paths.group_names(("Kern",*names[1:])):
            two_fields.BLOCKS = BLOCKS
            yield
    finally:
        two_fields.BLOCKS = blocks


def run(work,cpu):
    meta = describe(work)
    for group,(names,seeds) in GROUPS.items():
        folder = work/group
        source = {mode+"/Kern":meta["programs"][mode+"/"+names[0]] for mode in images.MODES}
        spec = dict(meta,programs=meta["programs"] | source)
        if cpu is not None:
            for mode,name in product(images.MODES,names):
                dest = folder/mode/("Kern" if name==names[0] else name)
                dest.mkdir(parents=True)
                shutil.copy(binary(work,mode,name),dest/"program")
        with schedule(names):
            print(group,flush=True)
            if cpu is not None:
                scalar_slots.collect(folder,cases(),seeds,spec,cpu,False)
            single_search.run(folder,cases(),seeds,spec,None)
        require(describe(work)==meta,"changed study inputs")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work",type=Path)
    cli.add_argument("--prior",type=Path)
    cli.add_argument("--collect",type=int,metavar="CPU")
    args = cli.parse_args()
    root = args.work.resolve()
    if args.collect is not None:
        require(args.prior,"specify baseline sources")
        build(root,args.prior.resolve())
    run(root,args.collect)
