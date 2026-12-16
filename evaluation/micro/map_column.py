"""Measure reuse of repeated keys in two-column map queries."""
import argparse
from functools import cache
import json
from pathlib import Path
from random import Random
from struct import pack
from unittest.mock import patch

from . import ROOT, digest, generate, images, map_tag_pair, map_writer as writer, oracle, writer_results
from ..contract import require

ARCHIVE = ROOT/"history/map_column"
BASE = "9e7d8b06c8e5bc60be47fb30f3a63daa76d9801fc696c683ef30213de15521fd"
TARGET = "934be6866f4d0f969c6fcdc16c75f0216c8edd18ac2865e685ee7f2f81105d75"
GROUPS = {group:(names,tuple(seed+83000000 for seed in seeds))
          for group,(names,seeds) in map_tag_pair.GROUPS.items() if group.startswith("batch")}
CALLERS,PEERS = writer.CALLERS,writer.PEERS
EXTRA = ("repeat-hole","repeat-switch","repeat-change","repeat-fallback")


def fresh(label):
    """Change the first key, second key or probe depth after a common prefix."""
    require(label in EXTRA,"unknown repeated column")
    rng = Random(52098617)
    cap = 131072
    raw = bytearray(b"pad")
    keys = [i*cap for i in range(7)]
    queries,table = [],{}
    for i in range(65535):
        k = keys[i%len(keys)]
        v = 0 if i%3==0 else rng.getrandbits(32)
        a,b = keys[1],17
        if label=="repeat-switch":
            b = keys[3]
            if i>=16384:
                a = rng.choice(keys[:3])
            if i>=49152:
                b = rng.choice(keys[:4])
        elif label=="repeat-change" and i>=2:
            a,b = rng.choice(keys[:4]),rng.choice(keys[:4])
        elif label=="repeat-fallback":
            a,b = rng.choice(keys[:4]),0
            if i==32767:
                a = keys[-1]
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
    require(map_tag_pair.cases().keys().isdisjoint(extra),"duplicate case")
    return map_tag_pair.cases() | extra


def check_programs(programs):
    old = json.loads((map_tag_pair.ARCHIVE/"programs.json").read_bytes())["inputs"]["programs"]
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
    meta = map_tag_pair.describe(root)
    meta["modules"]["map_column.py"] = digest(Path(__file__).read_bytes())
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
