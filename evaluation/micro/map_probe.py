"""Compare two and three scalar probes before scanning four adjacent slots."""
import argparse
from functools import cache
import json
from pathlib import Path
from random import Random
from struct import pack
from unittest.mock import patch

from . import ROOT, digest, generate, images, map_column, map_writer as writer, oracle, writer_results
from ..contract import require

ARCHIVE = ROOT/"history/map_probe"
BASE = "323f0dc06939df54039ddbc985f02cd319edd2e0fda046cb1e9c6b6744c8e061"
TARGET = "f611244bc3423d8776619351b9e84498fb8b8ad6cb7afd1cb3273ea95035322a"
GROUPS = {
    "scalar":(("Slop","Prior","Check","Clang"),(87030271,88177921)),
    "scalar-peers":(("Slop","Check","GCC","Rust"),(89335061,90441187)),
}
CALLERS,PEERS = writer.CALLERS,writer.PEERS
EXTRA = ("tail-two","tail-three","tail-six","tail-seven")


def fresh(label):
    """Cross the physical end with different space for a four-slot scan."""
    require(label in EXTRA,"unknown tail")
    rng = Random(21590413)
    cap = 131072
    home = cap-(2,3,6,7)[EXTRA.index(label)]
    keys = [home+i*cap for i in range(9)]
    raw = bytearray(b"pad")
    table,queries = {},[]
    for i in range(65535):
        k = keys[i%7] if i%8 else 0
        v = rng.getrandbits(32) if i%3 else 0
        a,b = rng.choice(keys),rng.choice(keys+[0])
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
    require(map_column.cases().keys().isdisjoint(extra),"duplicate case")
    return map_column.cases() | extra


def check_programs(programs):
    old = json.loads((map_column.ARCHIVE/"programs.json").read_bytes())["inputs"]["programs"]
    previous = json.loads((ROOT/"history/checksum_pairs.json").read_bytes())["inputs"]["cases"]
    prepared = {"Slop":"d29d3dd50730dc04762ffeb278481b93d44fc20dab855e1fc816cf9912862bfb",
                "Batch":"fb78c115f9e904d39fef4e45c9587e80e6907b6dbc2f9a08231e622270823357"}
    require(programs.keys()==old.keys(),"wrong program inventory")
    for mode in images.MODES:
        p = mode+"/"
        for peer in PEERS:
            require(programs[p+peer]==old[p+peer],"changed peer")
        for name,(prior,copy) in CALLERS.items():
            new,before = programs[p+name],programs[p+prior]
            key = "scalar" if name=="Slop" else "batch"
            pin = previous[key]["programs"]["Slop"]["sha256"] if mode=="process" else prepared[name]
            require(before["image"]==pin and before["source"]==old[p+name]["source"] and
                    before["bytes"]==old[p+name]["bytes"] and new==programs[p+copy] and
                    new["source"]==before["source"] and (new["image"]!=before["image"])==(name=="Slop"),
                    "wrong baseline, source or duplicate")


def describe(root):
    meta = map_column.describe(root)
    meta["modules"]["map_probe.py"] = digest(Path(__file__).read_bytes())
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
