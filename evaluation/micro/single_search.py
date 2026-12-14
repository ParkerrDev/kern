"""Local x86-64 timing of a Slop search that cannot reach a loop back edge."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import random
import shutil

from . import byte_prefix, digest, images, two_fields as trials
from .generate import vector
from .oracle import answer
from ..contract import require
from ..observe import write_report

CASES = ((256,256), (8191,8191), (8192,128), (8192,2081), (8192,8191), (8192,8192),
         (8193,2047), (8193,2050), (10351,4127), (16384,16384), (24937,14573),
         (32768,2256), (32768,32768), (49003,48017), (65536,2048), (65536,62612),
         (65536,65536), (85873,71721), (102803,102803), (131072,2700), (131072,131071),
         (131072,131072), (131073,3019), (131073,131073), (199391,147133),
         (524288,524288), (1048321,1048321))
SEEDS = (90173501, 10531497)
CONTROL_SEEDS = (88342197, 82537633)
# Keep the historical image keys used by the timer and earlier measurements.
COPIES = {"Kern":"Kern", "Prior":"Prior", "Same":"Kern", "Base":"Prior", "Twin":"Kern"}


def programs():
    rows = [byte_prefix.payload("byte_scan",n,p) for n,p in CASES]
    return {(mode,v.label):(v,reply) for mode in images.MODES for v,reply in rows}


def controls():
    rng = random.Random(17056973)
    records = {}
    for j in range(24):
        n = rng.randrange(8192,131073)
        off,key = rng.randrange(64),rng.randrange(256)
        if j<8:
            group,p = "inside",rng.randrange(2048,n)
        elif j<16:
            group,p = "miss",n
        elif j<20:
            group,p = "early",rng.randrange(128,2033)
        else:
            n = rng.randrange(131073,524289)
            group,p = "large",rng.randrange(2048,n)
        a = bytearray(rng.randbytes(n+off+1).replace(bytes([key]),bytes([(key+1)%256])))
        if off:
            a[off-1] = key
        a[n+off] = key
        if p<n:
            a[off+p] = a[off+n-1] = key
        v = vector(f"{group}-{n}-{off}-{key}-{p}","byte_scan",bytes(a),needle=key,offset=off,n=n)
        reply = answer(v.operation,v.packet)
        require(reply==bytes([0])+p.to_bytes(8,"little"),"wrong controlled first position")
        records["prepared",v.label] = (v,reply)
    require(len(records)==24,"duplicate control")
    return records


def copies(folder,target,meta,build):
    for name,peer in COPIES.items():
        source = folder/"prepared"/peer/"program"
        dest = target/"prepared"/name/"program"
        if build:
            dest.parent.mkdir(parents=True)
            shutil.copy2(source,dest)
        expected = meta["programs"]["prepared/"+peer]["image"]
        require(digest(dest.read_bytes())==expected,"changed duplicate image")


def decision(verdicts,key):
    actual = [verdicts[key+"/"+name] for name in ("Prior","Base")]
    same = [verdicts[key+"/"+name] for name in ("Same","Twin")]
    if actual[0]==actual[1] and same==["open","open"]:
        return actual[0]
    return "open"


def run(folder,inputs,seeds,meta,cpu,duplicates=False):
    runs = []
    names = trials.NAMES
    try:
        if duplicates:
            trials.NAMES = tuple(COPIES)
        for seed in seeds:
            if cpu is not None:
                trials.collect(folder,inputs,cpu,seed,meta)
            runs.append(trials.replay(folder,inputs,seed,meta))
    finally:
        trials.NAMES = names
    cells = {k:[r[k] for _,r in runs] for k in runs[0][1]}
    verdicts = {k:trials.verdict(v) for k,v in cells.items()}
    report = dict(inputs=meta,observations=[h for h,_ in runs],measurements=cells,verdicts=verdicts)
    if duplicates:
        report["outcomes"] = {k:decision(verdicts,"prepared/"+k) for _,k in inputs}
        print(Counter((k.split("-")[0],v) for k,v in report["outcomes"].items()))
    print(Counter((k.split("/")[0],k.split("/")[-1],v) for k,v in verdicts.items()))
    path = folder/"results.json"
    if path.exists():
        require(json.loads(path.read_bytes())==report,"changed results")
    else:
        write_report(path,report)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    cli.add_argument("--prior",type=Path,required=True)
    cli.add_argument("--collect",type=int,metavar="CPU")
    cli.add_argument("--controls",action="store_true",help="compare copies of both prepared images")
    args = cli.parse_args()
    folder = args.folder
    build = args.collect is not None
    if build:
        require(args.collect in os.sched_getaffinity(0),"timing CPU unavailable")
        if not args.controls:
            folder.mkdir(parents=True)
            byte_prefix.build(folder,args.prior)
    inputs = controls() if args.controls else programs()
    meta = byte_prefix.describe(folder,inputs,args.prior)
    meta["study"] = digest(Path(__file__).read_bytes())
    if args.controls:
        target = folder/"controls"
        copies(folder,target,meta,build)
        meta["copies"] = COPIES
        run(target,inputs,CONTROL_SEEDS,meta,args.collect,True)
    else:
        run(folder,inputs,SEEDS,meta,args.collect)


if __name__=="__main__":
    main()
