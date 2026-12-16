"""Measure predictions that reach the zero tag during a wrapped probe."""
import argparse
from functools import cache
import json
from pathlib import Path
from random import Random
from struct import pack
from unittest.mock import patch

from . import ROOT, digest, generate, images, map_distance, map_writer as writer, oracle, writer_results
from ..contract import require

ARCHIVE = ROOT/"history/map_lanes"
BASE = "3a9cdfa8f231fe6fd4faaab51bda6ea58bffb06fc4cecc090f25bda247f0860a"
TARGET = "7742093292bd372875d1328df0708764b069284e01daf71d493ef1216d3e422d"
GROUPS = {group:(names,tuple(seed+61000000 for seed in seeds))
          for group,(names,seeds) in map_distance.GROUPS.items() if group.startswith("batch")}
CALLERS,PEERS = writer.CALLERS,writer.PEERS
EXTRA = {"lane-mix":8,"lane-seven":7,"lane-eight":8,"lane-nine":10}


def fresh(label):
    """Wrap a collision chain over the zero tag and the SIMD boundary."""
    require(label in EXTRA,"unknown lane input")
    rng = Random(9043721)
    raw = bytearray(b"pad")
    cap = 131072
    keys = [0]+[i*cap-1 for i in range(1,13)]
    table,queries = {},[]
    for i in range(65535):
        k = keys[i%(EXTRA[label]+1)]
        v = 0 if i%3==0 else rng.getrandbits(32)
        a = keys[-1] if i==0 else rng.choice(keys[:EXTRA[label]+1])
        b = keys[1+i%8] if label=="lane-mix" else keys[EXTRA[label]+(label!="lane-nine")]
        table[k] = v
        queries.extend((a,b))
        raw.extend(pack("<IIII",k,v,a,b))
    case = generate.vector(label,"hash_map_lookup",raw,offset=3)
    answer = b"\0"+b"".join(pack("<BI",q in table,table.get(q,0)) for q in queries)
    require(answer==oracle.answer(case.operation,case.packet),"map oracle disagreement")
    return case,answer


@cache
def cases():
    new = {k:fresh(k) for k in EXTRA}
    extra = {(m,k):pair for m in images.MODES for k,pair in new.items()}
    require(map_distance.cases().keys().isdisjoint(extra),"duplicate case")
    return map_distance.cases() | extra


def check_programs(programs):
    old = json.loads((map_distance.ARCHIVE/"programs.json").read_bytes())["inputs"]["programs"]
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
    meta = map_distance.describe(root)
    meta["modules"]["map_lanes.py"] = digest(Path(__file__).read_bytes())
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
