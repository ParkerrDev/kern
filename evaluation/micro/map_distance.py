"""Measure predictions that reach the zero tag during a wrapped probe."""
import argparse
from functools import cache
import json
from pathlib import Path
from random import Random
from struct import pack
from unittest.mock import patch

from . import ROOT, digest, generate, images, map_wrap, map_writer as writer, oracle, writer_results
from ..contract import require

ARCHIVE = ROOT/"history/map_distance"
BASE = "630b9b44a187bdc6ff64c572f37d3cb38922fcacbb7129e4ef15e9d3ee274cc5"
TARGET = "3e762a6935ae708f5a95c84491b57aca8d53d9ddf214d166b408cebe2f387f0d"
GROUPS = {group:(names,tuple(seed+53000000 for seed in seeds))
          for group,(names,seeds) in map_wrap.GROUPS.items() if group.startswith("batch")}
CALLERS,PEERS = writer.CALLERS,writer.PEERS
EXTRA = tuple("distance-"+str(d) for d in range(4))


GAPS = ("four-live","four-miss","gap-occupied","long-run")


def fresh(label):
    """Shift a five-key cluster relative to a live tag in slot zero."""
    require(label in EXTRA+GAPS,"unknown distance")
    rng = Random(13086559)
    raw = bytearray(b"pad")
    cap = 131072
    home = (-EXTRA.index(label))%cap if label in EXTRA else cap-2
    keys = [0]+[home+i*cap for i in range(1,7)]
    inserts = keys[:6]
    if label in GAPS:
        inserts = keys[:5]
        if label=="four-miss":
            inserts = keys[:4]
        elif label=="gap-occupied":
            inserts = keys[:4]+[3]
        elif label=="long-run":
            inserts = keys+[home+i*cap for i in range(7,18)]
    table,queries = {},[]
    for i in range(65535):
        k = inserts[i%len(inserts)]
        v = 0 if k==0 else rng.getrandbits(32)
        a = rng.choice(keys[:5])
        b = keys[5+i%2] if i>=65531 else rng.choice(keys[1:5])
        if label in GAPS:
            b = rng.choice(inserts[1:]) if label=="long-run" else rng.choice(keys[1:5])
        table[k] = v
        queries.extend((a,b))
        raw.extend(pack("<IIII",k,v,a,b))
    case = generate.vector(label,"hash_map_lookup",raw,offset=3)
    answer = b"\0"+b"".join(pack("<BI",q in table,table.get(q,0)) for q in queries)
    require(answer==oracle.answer(case.operation,case.packet),"map oracle disagreement")
    return case,answer


@cache
def cases():
    new = {k:fresh(k) for k in EXTRA+GAPS}
    extra = {(m,k):pair for m in images.MODES for k,pair in new.items()}
    require(map_wrap.cases().keys().isdisjoint(extra),"duplicate case")
    return map_wrap.cases() | extra


def check_programs(programs):
    old = json.loads((map_wrap.ARCHIVE/"programs.json").read_bytes())["inputs"]["programs"]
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
    meta = map_wrap.describe(root)
    meta["modules"]["map_distance.py"] = digest(Path(__file__).read_bytes())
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
