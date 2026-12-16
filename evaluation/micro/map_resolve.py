"""Measure scalar resolution of the first matching or vacant vector lane."""
import argparse
from functools import cache
import json
from pathlib import Path
from random import Random
from struct import pack
from unittest.mock import patch

from . import ROOT, digest, generate, images, map_probe, map_writer as writer, oracle, writer_results
from ..contract import require

ARCHIVE = ROOT/"history/map_resolve"
BASE = "5f6242b5154e1ebf1696ed6c72aab2b61f21989fd17ab564d95192125a7de336"
TARGET = "aea43ceff15ee22d043c57c44a98fe1f0c2e996ab03fb612f0d0df86fa933ee9"
GROUPS = {
    "scalar":(("Slop","Prior","Check","Clang"),(97112351,98300683)),
    "scalar-peers":(("Slop","Check","GCC","Rust"),(99321491,100150033)),
}
CALLERS,PEERS = writer.CALLERS,writer.PEERS
EXTRA = ("scatter-two","scatter-three","scatter-four","scatter-five")


def fresh(label):
    """Place a vacancy in each of the four lanes across 1,024 clusters."""
    require(label in EXTRA,"unknown cluster")
    size = 2+EXTRA.index(label)
    rng = Random(12065387)
    cap = 131072
    raw = bytearray(b"pad")
    table,queries = {},[]
    for i in range(65535):
        home = (i%1024)*128+13
        k = home+cap*(i//1024%size)
        v = rng.getrandbits(32) if i%3 else 0
        a = home+cap*rng.randrange(size+2)
        b = rng.randrange(1024)*128+13+cap*rng.randrange(2,size+2)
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
    require(map_probe.cases().keys().isdisjoint(extra),"duplicate case")
    return map_probe.cases() | extra


def check_programs(programs):
    old = json.loads((map_probe.ARCHIVE/"programs.json").read_bytes())["inputs"]["programs"]
    require(programs.keys()==old.keys(),"wrong program inventory")
    for mode in images.MODES:
        p = mode+"/"
        for peer in PEERS:
            require(programs[p+peer]==old[p+peer],"changed peer")
        for name,(prior,copy) in CALLERS.items():
            new,before = programs[p+name],programs[p+prior]
            require(before==old[p+name] and new==programs[p+copy] and
                    new["source"]==before["source"] and (new["image"]!=before["image"])==(name=="Slop"),
                    "wrong baseline, source or duplicate")


def describe(root):
    meta = map_probe.describe(root)
    meta["modules"]["map_resolve.py"] = digest(Path(__file__).read_bytes())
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
