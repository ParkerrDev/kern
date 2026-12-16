"""Measure widening untagged batch probes from the home slot."""
import argparse
from functools import cache
import json
from pathlib import Path
from random import Random
from struct import pack
from unittest.mock import patch

from . import ROOT, digest, generate, images, map_compact, map_writer as writer, oracle, writer_results
from ..contract import require

ARCHIVE = ROOT/"history/map_front"
BASE = "4ed21c2ab977831aea2f3e9b7381b5117d17aeed43cc3859a02ff8edea8d5c89"
TARGET = "d7262fd158f982b27fa75c741e3bf2c61a6950fc238d98072ee0d0aa3506cd05"
GROUPS = {
    "batch":(("Batch","Earlier","Twin","Clang"),(120389737,121687363)),
    "batch-peers":(("Batch","Twin","GCC","Rust"),(123271551,124709751)),
}
CALLERS,PEERS = writer.CALLERS,writer.PEERS
EXTRA = ("front-four","front-eight","front-deep","front-wrap")


def fresh(label):
    """Widen or leave the vector loop partway through a padded input."""
    require(label in EXTRA,"unknown front case")
    rng = Random(1784537)
    cap = 131072
    start = cap-4 if label=="front-four" else cap-8
    n = 3 if label=="front-four" else 7 if label=="front-eight" else 8
    keys = [start+i*cap for i in range(n)]
    keys += [128*i for i in range(1,10)]
    raw = bytearray(b"pad")
    table,queries = {},[]
    for i in range(65535):
        k = keys[i%len(keys)]
        v = 0 if k==start else rng.getrandbits(32)
        a = rng.choice(keys[:3]+[0,128])
        b = rng.choice(keys[:3]+[256,384])
        if i>=32769:
            if label=="front-wrap":
                b = cap-1 if i==32769 else rng.choice(keys)
            else:
                b = start+9*cap if i==32769 else rng.choice(keys+[start+9*cap])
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
    require(map_compact.cases().keys().isdisjoint(extra),"duplicate case")
    return map_compact.cases() | extra


def check_programs(programs):
    old = json.loads((map_compact.ARCHIVE/"programs.json").read_bytes())["inputs"]["programs"]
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
    meta = map_compact.describe(root)
    meta["modules"]["map_front.py"] = digest(Path(__file__).read_bytes())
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
