"""Checked copies to discarded, resident and reused anonymous memory on x86-64."""
import argparse
from itertools import permutations, product
import json
import lzma
import os
from pathlib import Path
import random
import shutil
from statistics import median
import subprocess

from . import ROOT, canonical, compare, copy_batch, digest, pair_replay, two_fields, word_summary
from ..contract import require
from ..observe import Capture
from ..observe.report import audit

SIZES = (65535,65536,65537,131071,262144,524325,1048576,2097152)
OFFSETS = ((0,0),(16,64),(23,11))
STATES = ("Discarded","Resident","Second","Fourth")
PEERS = ("Prior","libc")
SEEDS = (738151,415327)
DEST = pair_replay.COPY_TILES/"pages.json.xz"
BINARIES = {
    "Kern": ("current","b65beafe0e3ad40a8714e8f09489a2705f76d1cdb9a6c9a77130662287707ec7"),
    "Prior": ("previous","b719b5c68581635718933bb358c202e8df1643aad7913966e935ffb3961afdfc"),
}


def schedule(seed):
    rng = random.Random(seed)
    orders = list(permutations(range(3)))
    cases = list(product(SIZES,OFFSETS,range(len(STATES))))
    blocks,warm = two_fields.BLOCKS,two_fields.WARM
    require(blocks%len(orders)==0,"unbalanced block count")
    plan = {k:rng.sample(orders,warm)+rng.sample(orders*(blocks//len(orders)),blocks) for k in cases}
    for block in range(warm+blocks):
        for n,(a,b),state in rng.sample(cases,len(cases)):
            yield (block,n,a,b,state),plan[n,(a,b),state][block]


def analyze(seed,raw):
    rows = iter(raw.splitlines())
    groups = {name:{} for name in STATES}
    for case,order in schedule(seed):
        block,n,a,b,state = case
        times = {}
        for i in order:
            row = tuple(map(int,next(rows,"").split()))
            require(len(row)==7 and row[:-1]==(*case,i) and row[-1]>0,"invalid copy observation")
            times[i] = row[-1]
        if block>=two_fields.WARM:
            for i,peer in enumerate(PEERS,1):
                key = (f"{n}-{a}-{b}",peer)
                groups[STATES[state]].setdefault(key,[]).append(
                    (times[0],times[i],order.index(0)<order.index(i)))
    require(next(rows,None) is None,"extra observations")
    return {name:two_fields.estimate(group,seed+i) for i,(name,group) in enumerate(groups.items())}


def build(folder,programs,current,prior):
    assembly = [".intel_syntax noprefix",".text"]
    hints = []
    images = {}
    extracted = []
    for peer,tree in (("Kern",current),("Prior",prior)):
        label,expected = BINARIES[peer]
        image = (programs/peer/"program").read_bytes()
        images[peer] = digest(image)
        code = copy_batch.extract(folder,tree,label,image)
        require(digest(code)==expected,"wrong measured helper")
        extracted.append(code)
        assembly += [".p2align 6",".global "+label+"_copy",label+"_copy:","mov r10,[rsp+8]",
                     f"lea r11,[rip+{label}_hint]",f'.incbin "{label}.bin"']
        hints += [".balign 64",".global "+label+"_hint",label+"_hint: .quad 0"]
    (folder/"helpers.s").write_text("\n".join([*assembly,".bss",*hints])+"\n")
    subprocess.run(["as","--64","helpers.s","-o","helpers.o"],cwd=folder,check=True,timeout=15)
    subprocess.run(["clang",*copy_batch.FLAGS,ROOT/"copy_pages.c","helpers.o","-o","pages"],
                   cwd=folder,check=True,timeout=30)
    binary = (folder/"pages").read_bytes()
    require(all(binary.count(code)==1 for code in extracted),"copy helper changed")
    return dict(programs=images,helpers={k:h for k,(_,h) in BINARIES.items()},
                binary=digest(binary),libc=digest(Path("/usr/lib/libc.so.6").read_bytes()),
                sources={p:digest((ROOT/p).read_bytes()) for p in
                         ("copy_pages.c","copy_pages.py","two_fields.py","copy_batch.py")},
                tools={t:digest(Path(shutil.which(t)).read_bytes()) for t in ("clang","as","ld","objcopy")})


def measure(folder,cpu,seed,inputs):
    data = "".join(" ".join(map(str,(*case,i)))+"\n" for case,order in schedule(seed) for i in order)
    path = folder/(str(seed)+".json")
    cpus = os.sched_getaffinity(0)
    try:
        with Capture(path,exclude=[cpu]) as capture:
            os.sched_setaffinity(0,{cpu})
            capture.metadata.update(host=compare.host(),seed=seed,inputs=inputs)
            with capture.trial("copy","pages",0):
                run = subprocess.run([folder/"pages"],input=data.encode(),capture_output=True,
                                     check=True,timeout=180)
            require(not run.stderr and digest((folder/"pages").read_bytes())==inputs["binary"],"copy drift")
            capture.metadata["samples"] = digest(run.stdout)
    finally:
        os.sched_setaffinity(0,cpus)
    host = audit(path)
    require(host["window"]["completed"] and len(host["trials"])==1 and host["trials"][0]["completed"]
            and host["observer"]["target_cpus"]==[cpu],"incomplete copy capture")
    return dict(raw=run.stdout.decode("ascii"),observer=host["observer"],readings=host["samples"],
                risks=host["risks"],changes=host["changes"],gaps=host["gaps"],metrics=host["metrics"],
                metadata=host["metadata"],trace_sha256=host["trace_sha256"])


def tables(runs):
    lines = ["| Destination | Reference | Faster | Open | Slower | Median ratio | Range |",
             "| --- | --- | ---: | ---: | ---: | ---: | --- |"]
    for state in STATES:
        for peer in PEERS:
            pairs = [[run["estimates"][state][f"{n}-{a}-{b}/{peer}"] for run in runs]
                     for n,(a,b) in product(SIZES,OFFSETS)]
            cells = [two_fields.verdict(rows) for rows in pairs]
            counts = [str(cells.count(d)) for d in word_summary.DIRECTIONS]
            points = [r["ratio"] for rows in pairs for r in rows]
            label = "Prior Slop" if peer=="Prior" else "Checked libc"
            lines.append("| "+" | ".join([state,label,*counts,f"{median(points):.4f}",
                                         f"{min(points):.4f} to {max(points):.4f}"])+" |")
    return "\n".join(lines)


def validate(runs,windows,replay=False):
    for seed,run in zip(SEEDS,runs,strict=True):
        meta = run["metadata"]
        require(meta["seed"]==seed and meta["samples"]==digest(run["raw"].encode()),"changed copy samples")
        require(meta["inputs"]["libc"]==windows["libc"],"different libc")
        for k,(_,h) in BINARIES.items():
            require(meta["inputs"]["programs"][k]==windows["programs"]["prepared/"+k]["image"]
                    and meta["inputs"]["helpers"][k]==h,"different measured copy")
        require(meta["host"]["affinity"]==run["observer"]["target_cpus"] and run["readings"]>1,
                "wrong host capture")
        if replay:
            require(run["estimates"]==analyze(seed,run["raw"]),"different copy estimates")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--collect",nargs=4,type=Path,metavar=("DEST","PREPARED","CURRENT","PRIOR"))
    mode.add_argument("--replay",action="store_true")
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    if args.collect:
        folder,programs,current,prior = args.collect
        require(args.cpu in os.sched_getaffinity(0),"missing or unavailable CPU")
        folder.mkdir(parents=True)
        inputs = build(folder,programs,current,prior)
        runs = [measure(folder,args.cpu,s,inputs) for s in SEEDS]
        for seed,run in zip(SEEDS,runs,strict=True):
            run["estimates"] = analyze(seed,run["raw"])
        windows = json.loads((programs.parent/"results.json").read_bytes())["inputs"]
        validate(runs,windows)
        with lzma.open(folder/DEST.name,"xb",preset=2) as f:
            f.write(canonical(runs))
    else:
        runs = json.loads(lzma.decompress(DEST.read_bytes()))
        windows = word_summary.read(pair_replay.COPY_TILES,"windows")["inputs"]
        validate(runs,windows,args.replay)
    print(tables(runs))
