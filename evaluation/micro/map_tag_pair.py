"""Measure the next two eligible slots around a displaced zero key."""
import argparse
from functools import cache
import json
from pathlib import Path
from random import Random
from struct import pack
from unittest.mock import patch

from . import ROOT, digest, generate, images, map_lanes, map_writer as writer, oracle, writer_results
from ..contract import require

ARCHIVE = ROOT/"history/map_tag_pair"
BASE = "77b0b51ad295499c9fb3793a6aac3a3d2c3abde128ee7812215a250fb25aabbb"
TARGET = "1c04871be1f921be26e5810202c58018b00f058c0558048d67db034fbd7b26eb"
GROUPS = {group:(names,tuple(seed+73000000 for seed in seeds))
          for group,(names,seeds) in map_lanes.GROUPS.items() if group.startswith("batch")}
CALLERS,PEERS = writer.CALLERS,writer.PEERS
EXTRA = ("pair-inside","pair-wrap","pair-vacant","pair-retry")


def fresh(label):
    """Probe across a tag displaced by earlier keys with home zero."""
    require(label in EXTRA,"unknown tagged pair")
    rng = Random(34145093)
    cap = 131072
    tag = {"pair-inside":3,"pair-wrap":2,"pair-vacant":0,"pair-retry":4}[label]
    home = (tag-3)%cap
    # Place the zero tag at its requested position. Fill any missing
    # slots before it, starting at home, then add colliding keys.
    prefix = [i*cap for i in range(1,tag+1)]
    keys = [home+i*cap for i in range(8,24)]
    if label=="pair-vacant":
        # Leave offset two vacant. An unrelated key occupies offset four.
        inserts = [0,keys[0],keys[1],1]
    else:
        inserts = prefix+[0]+keys[:{"pair-inside":1,"pair-wrap":2,"pair-retry":12}[label]]
    raw = bytearray(b"pad")
    table,queries = {},[]
    for i in range(65535):
        k = inserts[i%len(inserts)]
        v = 0 if i%3==0 else rng.getrandbits(32)
        a = rng.choice(inserts)
        b = keys[2] if label=="pair-vacant" else rng.choice(inserts[-2:])
        if label=="pair-retry" and i%2:
            b = keys[-1]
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
    require(map_lanes.cases().keys().isdisjoint(extra),"duplicate case")
    return map_lanes.cases() | extra


def check_programs(programs):
    old = json.loads((map_lanes.ARCHIVE/"programs.json").read_bytes())["inputs"]["programs"]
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
    meta = map_lanes.describe(root)
    meta["modules"]["map_tag_pair.py"] = digest(Path(__file__).read_bytes())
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
