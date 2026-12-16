"""Measure a complete small map copied into two vectors for batch queries."""
import argparse
from functools import cache
import json
from pathlib import Path
from random import Random
from struct import pack
from unittest.mock import patch

from . import ROOT, digest, generate, images, map_resolve, map_writer as writer, oracle, writer_results
from ..contract import require

ARCHIVE = ROOT/"history/map_compact"
BASE = "259ba568ca69640d9b47fbf99c814c3f74079040d107938152dad58e530f5e70"
TARGET = "48f5ee4ba0796dc5880465b4d785f0661df6fccec342286c0005ac5282771b9b"
GROUPS = {
    "batch":(("Batch","Earlier","Twin","Clang"),(112389737,113687363)),
    "batch-peers":(("Batch","Twin","GCC","Rust"),(115271551,116709751)),
}
CALLERS,PEERS = writer.CALLERS,writer.PEERS
EXTRA = ("compact-eight","compact-nine","compact-far","compact-change")


def fresh(label):
    """Check the lane limit, a remote slot and the end of an equal prefix."""
    require(label in EXTRA,"unknown compact case")
    rng = Random(1883759)
    cap = 131072
    keys = [cap-1+i*cap for i in range(8)]
    if label=="compact-nine":
        keys.append(9*cap-1)
    if label=="compact-far":
        keys[-1] = cap//2
    if label=="compact-change":
        keys[1] = 0
    raw = bytearray(b"pad")
    table,queries = {},[]
    for i in range(65535):
        k = keys[i%len(keys)]
        v = 0 if k==0 else rng.getrandbits(32)
        a = keys[0] if i==0 else rng.choice(keys+[0])
        b = rng.choice(keys+[0xffffffff])
        if label=="compact-change" and i<32769:
            a,b = 0,keys[7]
        table[k] = v
        queries.extend((a,b))
        raw.extend(pack("<IIII",k,v,a,b))
    case = generate.vector(label,"hash_map_lookup",raw,offset=3)
    answer = bytes(1)+b"".join(pack("<BI",q in table,table.get(q,0)) for q in queries)
    require(answer==oracle.answer(case.operation,case.packet),"map oracle disagreement")
    return case,answer


@cache
def cases():
    new = {k:fresh(k) for k in EXTRA}
    extra = {(m,k):pair for m in images.MODES for k,pair in new.items()}
    require(map_resolve.cases().keys().isdisjoint(extra),"duplicate case")
    return map_resolve.cases() | extra


def check_programs(programs):
    old = json.loads((map_resolve.ARCHIVE/"programs.json").read_bytes())["inputs"]["programs"]
    require(programs.keys()==old.keys(),"wrong program inventory")
    for mode in images.MODES:
        p = mode+"/"
        for peer in PEERS:
            require(programs[p+peer]==old[p+peer],"changed peer")
        for name,(prior,copy) in CALLERS.items():
            new,before = programs[p+name],programs[p+prior]
            require(before==old[p+name] and new==programs[p+copy] and
                    new["source"]==before["source"] and (new["image"]!=before["image"])==(name=="Batch"),
                    "wrong baseline, source or duplicate")


def describe(root):
    meta = map_resolve.describe(root)
    meta["modules"]["map_compact.py"] = digest(Path(__file__).read_bytes())
    return meta


def configured():
    return patch.multiple(writer,BASE=BASE,TARGET=TARGET,BLOCKS=48,GROUPS=GROUPS,
                          cases=cases,describe=describe,check_programs=check_programs)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("build","collect","export","verify","replay"))
    cli.add_argument("--work",type=Path)
    cli.add_argument("--archive",type=Path,default=ARCHIVE)
    cli.add_argument("--prior",type=Path)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    if args.action!="replay" and not args.work:
        cli.error("supply --work")
    if args.action in ("collect","export") and args.cpu is None:
        cli.error("supply --cpu")
    root = args.work.resolve() if args.work else None
    with configured():
        if args.action in ("build","collect"):
            if not args.prior:
                cli.error("supply --prior")
            writer.build(root,args.prior.resolve(),images.PROJECT)
            describe(root)
            if args.action=="collect":
                writer.collect(root,args.cpu)
        elif args.action=="export":
            writer_results.export(root,args.archive,args.cpu)
        else:
            meta = json.loads((args.archive/"programs.json").read_bytes())["inputs"]
            for name,pin in meta["modules"].items():
                require(name in {p.name for p in ROOT.glob("*.py")} and
                        digest((ROOT/name).read_bytes())==pin,"changed collector")
            writer_results.replay(args.archive,root if args.action=="verify" else None)
