"""Measure predictions that reach the zero tag during a wrapped probe."""
import argparse
from functools import cache
import json
from pathlib import Path
from random import Random
from struct import pack
from unittest.mock import patch

from . import ROOT, digest, generate, images, map_tag, map_writer as writer, oracle, writer_results
from ..contract import require

ARCHIVE = ROOT/"history/map_wrap"
BASE = "bb867a736ea5110bbc708608139f32316ad699691a95e71f3b5b99e3095a287c"
TARGET = "f4ff1a64a7737a3b94b9d34ad251311063c505fbd724505a0c4b4fe1b050a198"
GROUPS = {group:(names,tuple(seed+33000000 for seed in seeds))
          for group,(names,seeds) in map_tag.GROUPS.items()}
CALLERS,PEERS = writer.CALLERS,writer.PEERS
EXTRA = ("third-hit","third-empty","third-retry","third-last")


def fresh(label):
    """Put the tag between the second and third nonzero probes."""
    require(label in EXTRA,"unknown wrap case")
    rng = Random(86290121)
    raw = bytearray(b"pad")
    cap = 131072
    start = cap-2
    third = cap+start
    fourth = third+cap
    keys = [start,start+1,0]
    if label!="third-empty":
        keys.append(third)
    else:
        keys.extend((17,cap+17))
    if label in ("third-retry","third-last"):
        keys.append(fourth)
    table,queries = {},[]
    for i in range(65535):
        k = keys[i%len(keys)]
        v = 0 if k==0 else rng.getrandbits(32)
        a = rng.choice((0,start,start+1,third))
        b = fourth if label=="third-retry" or (label=="third-last" and i==65534) else third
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
    require(map_tag.cases().keys().isdisjoint(extra),"duplicate case")
    return map_tag.cases() | extra


def check_programs(programs):
    old = json.loads((map_tag.ARCHIVE/"programs.json").read_bytes())["inputs"]["programs"]
    require(programs.keys()==old.keys(),"wrong program inventory")
    for mode in images.MODES:
        p = mode+"/"
        for peer in PEERS:
            require(programs[p+peer]==old[p+peer],"changed peer")
        for name,(prior,copy) in CALLERS.items():
            new,before = programs[p+name],programs[p+prior]
            require(before==old[p+name] and new==programs[p+copy] and
                    new["source"]==before["source"] and new["image"]!=before["image"],
                    "wrong baseline, source or duplicate")


def describe(root):
    meta = map_tag.describe(root)
    meta["modules"]["map_wrap.py"] = digest(Path(__file__).read_bytes())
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
