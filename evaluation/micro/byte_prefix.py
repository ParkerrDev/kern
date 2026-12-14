"""Local x86-64 search and comparison timings at different prefix lengths."""
import argparse
from itertools import product
import json
import os
from pathlib import Path

from . import digest, images, measure, two_fields as trials
from .generate import NEEDLE, stream, vector
from .oracle import answer
from ..contract import require
from ..observe import write_report

SEEDS = (8765129, 30297149)
# Include a short slice, the last pending search, the first immediate
# search and a longer input. A first position equal to size means absent.
CASES = ((256,64), (8191,115), (8192,73), (8192,127), (8192,128),
         (8192,8191), (32768,32), (32768,107), (32768,32768))


def payload(op, size, first):
    require(op in ("byte_scan","byte_compare") and 0 <= first <= size,"invalid case")
    offset = 13
    raw = stream(48115,op,size+offset).replace(bytes([NEEDLE]), b"\x00")
    left = bytearray(raw)
    right = bytearray(raw) if op=="byte_compare" else bytearray()
    if first<size:
        pos = offset+first
        left[pos] = NEEDLE
        if right:
            right[pos] = 255 if first%2 else 0
    v = vector(f"{op}-{size}-{first}",op,bytes(left),bytes(right),offset=offset)
    return v,answer(op,v.packet)


def cases():
    data = [payload(op,n,p) for op in ("byte_scan","byte_compare") for n,p in CASES]
    return {(m,v.label):(v,reply) for m in images.MODES for v,reply in data}


def build(root, prior):
    # Both compilers see exactly the same Kern program.
    for mode in images.MODES:
        control = images.build(root/"control",mode,"Kern",compiler=prior.resolve())
        (root/mode).mkdir()
        control.parent.rename(root/mode/"Prior")
        for name in trials.NAMES:
            if name!="Prior":
                images.build(root,mode,name)


def describe(root, inputs, prior):
    def checksum(path):
        return digest(path.read_bytes())
    programs = {}
    for mode,name in product(images.MODES,trials.NAMES):
        folder = root/mode/name
        src = images.SOURCES["Kern" if name=="Prior" else name]
        expected = images.source_text(src,mode).encode()
        require((folder/src.name).read_bytes()==expected,"changed program source")
        if name=="Rust":
            require((folder/"src/bin/micro.rs").read_bytes()==expected,"changed Rust source")
        programs[f"{mode}/{name}"] = dict(source=digest(expected),image=checksum(folder/"program"))
    libc = {Path(line.split()[-1]) for line in Path("/proc/self/maps").read_text().splitlines()
            if line.endswith("/libc.so.6")}
    require(len(libc)==1,"expected one host libc")
    return dict(programs=programs,runner=checksum(Path(__file__)),libc=checksum(libc.pop()),
                sources=images.inputs(),prior=checksum(prior),tools=images.tool_info(),
                modules={m.__name__:checksum(Path(m.__file__)) for m in (images,measure,trials)},
                cases={k:[digest(v.packet),digest(reply)] for (_,k),(v,reply) in inputs.items()})


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    cli.add_argument("--prior",type=Path,required=True)
    cli.add_argument("--collect",type=int,metavar="CPU",help="build and measure on this logical CPU")
    args = cli.parse_args()
    inputs = cases()
    if args.collect is not None:
        require(args.collect in os.sched_getaffinity(0),"timing CPU unavailable")
        args.folder.mkdir(parents=True)
        build(args.folder,args.prior)
    meta = describe(args.folder,inputs,args.prior)
    if args.collect is not None:
        for seed in SEEDS:
            trials.collect(args.folder,inputs,args.collect,seed,meta)
    runs = [trials.replay(args.folder,inputs,seed,meta) for seed in SEEDS]
    cells = {k:[r[k] for _,r in runs] for k in runs[0][1]}
    report = dict(inputs=meta,observations=[h for h,_ in runs],measurements=cells,
                  verdicts={k:trials.verdict(v) for k,v in cells.items()})
    path = args.folder/"results.json"
    if path.exists():
        require(json.loads(path.read_bytes())==report,"changed results")
    else:
        write_report(path,report)
    for key,rows in cells.items():
        print(key,trials.verdict(rows),*(round(r["ratio"],4) for r in rows))


if __name__=="__main__":
    main()
