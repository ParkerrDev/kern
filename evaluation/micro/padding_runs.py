"""Balanced eight-program trials with both the original and padded operands."""
import argparse
import gzip
import json
import os
from pathlib import Path
import random

from . import ROOT, canonical, digest, images, input_pages, measure, split_hints
from . import two_fields, window_comparisons as windows, window_padding as variants
from .generate import vector
from ..contract import require
from ..observe import Capture
from ..observe.report import audit

DEST = ROOT/"history/window_padding"
SEEDS = {
    "small":(35014907,29852437), "medium":(40086523,53418767),
    "large":(67292389,32446991), "long":(83254169,59987261),
    "records":(49017263,48491341), "windows":(90472159,78533201),
    "low":(15554213,54903229), "high":(58871213,84571223),
    "line0":(77258789,77092589), "line1":(57905213,20512711),
    "line2":(96721547,52785829), "line3":(70743151,45037523),
}
LAYOUTS = dict(zip(("small","medium","large","long"),split_hints.LAYOUTS,strict=True))
PROGRAMS = variants.PROGRAMS
PAIRS = [("Slop",p) for p in PROGRAMS[1:]]+[(p,"Old"+p) for p in variants.NAMES[1:]]
CLOCKS = ("wall_ns","prepared_ns")


def line(index):
    # Keep the full packet length, record order and all replies fixed.
    width,step = 279,320
    left,right,reply = split_hints.packet(width,step,3)
    output = {}
    for start in range(index,64,4):
        before,after = bytes(start),bytes(63-start)
        label = f"{width}-third-{start}"
        item = vector(label,"byte_compare",before+left+after,before+right+after,
                      n=width,offset=start,needle=step//16-1)
        output[label] = item,reply
    return output


def cases(name):
    require(name in SEEDS,"unknown group")
    if name.startswith("line"):
        return line(int(name[-1]))
    if name in LAYOUTS:
        group = split_hints.fresh([LAYOUTS[name]])
    elif name=="records":
        group = input_pages.records()
    elif name=="windows":
        group = windows.programs()
    else:
        group = input_pages.operations()
        group = {k:v for k,v in group.items() if (int(k[1].split("-")[-1])<=4096)==(name=="low")}
    return {k:v for (_,k),v in group.items()}


def orders(rng):
    # The differences of successive indices cover 1..7 modulo eight.
    # Adding four reverses a row. Every ordered pair is adjacent once
    # and each program occurs before every other program four times.
    pattern = (0,1,7,2,6,3,5,4)
    require(len(PROGRAMS)==8 and two_fields.BLOCKS==240,"wrong design size")
    rows = []
    for _ in range(30):
        names = rng.sample(PROGRAMS,8)
        rows.extend(tuple(names[(x+i)%8] for x in pattern) for i in range(8))
    rng.shuffle(rows)
    return [tuple(rng.sample(PROGRAMS,8)) for _ in range(two_fields.WARM)]+rows


def schedule(seed,keys):
    rng = random.Random(seed)
    keys = sorted(keys)
    per_case = {key:orders(rng) for key in keys}
    for i in range(-two_fields.WARM,two_fields.BLOCKS):
        for key in rng.sample(keys,len(keys)):
            yield i,key,per_case[key][i+two_fields.WARM]


def inputs(name,batch):
    modules = (measure,images,two_fields,windows,input_pages,split_hints,variants)
    return dict(group=name,runner=digest(Path(__file__).read_bytes()),
                modules={m.__name__:digest(Path(m.__file__).read_bytes()) for m in modules},
                packets={k:[digest(v.packet),digest(a)] for k,(v,a) in batch.items()})


def describe(folder):
    compiler = images.PROJECT/"slop-cross"
    return dict(programs=variants.check(folder),tools=images.tool_info(compiler),
                cargo={k:digest((images.RUST/k).read_bytes()) for k in images.rust_files()},
                libc=digest(Path("/usr/lib/libc.so.6").read_bytes()))


def collect(root,group,cpu):
    programs = root/"programs"
    meta = describe(programs)
    batch = cases(group)
    keys = inputs(group,batch)
    saved = os.sched_getaffinity(0)
    require(cpu in saved and len(saved)>1,"choose a timing CPU and leave an observer CPU")
    for seed in SEEDS[group]:
        folder = root/group/str(seed)
        folder.mkdir(parents=True)
        rows = []
        with Capture(folder/"host.json",exclude=[cpu]) as cap:
            try:
                os.sched_setaffinity(0,{cpu})
                with cap.trial("placement",group,0):
                    for block,key,order in schedule(seed,batch):
                        times = [[p,measure.trial(programs/p/"program",*batch[key],True)] for p in order]
                        rows.append([block,key,times])
            finally:
                os.sched_setaffinity(0,saved)
            raw = canonical(rows)
            (folder/"samples.gz").write_bytes(gzip.compress(raw,mtime=0))
            cap.metadata.update(build=meta,study=keys,seed=seed,cpu=cpu,samples=digest(raw))
        require(audit(folder/"host.json")["metadata"]["samples"]==digest(raw),"changed run")
        require(variants.check(programs)==meta["programs"],"changed program")


def pairs(rows,batch,seed):
    out = {k:{} for k in CLOCKS}
    for row,(i,key,order) in zip(rows,schedule(seed,batch),strict=True):
        require(row[:2]==[i,key] and tuple(n for n,_ in row[2])==order,"changed order")
        times = dict(row[2])
        reply = digest(batch[key][1])
        for info in times.values():
            require(set(info)=={"output","exit","wall_ns","prepared_ns","user_us","system_us","maxrss_kib"}
                    and all(type(v) is int and v>=0 for k,v in info.items() if k!="output"),"unexpected sample")
            require(info["exit"]==0 and info["output"]==reply,"wrong reply")
            require(0<info["prepared_ns"]<=info["wall_ns"],"wrong timing boundaries")
        if i<0:
            continue
        for a,b in PAIRS:
            first = order.index(a)<order.index(b)
            for clock in CLOCKS:
                out[clock].setdefault((key,a,b),[]).append((times[a][clock],times[b][clock],first))
    return out


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    opt = cli.add_mutually_exclusive_group(required=True)
    opt.add_argument("--build",action="store_true")
    opt.add_argument("--collect",choices=SEEDS)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    target = args.folder.resolve()
    if args.build:
        for program in PROGRAMS:
            variants.compile_one(target/"programs",program)
        print(json.dumps(describe(target/"programs"),indent=2))
    else:
        collect(target,args.collect,args.cpu)
