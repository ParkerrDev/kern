"""Reproduce the x86-64 map probe comparison with the pinned writer protocol."""
import argparse
from functools import cache
import json
from pathlib import Path
from random import Random
from struct import pack
from unittest.mock import patch

from . import ROOT, digest, generate, images, map_writer as writer, oracle, writer_results
from ..contract import require

ARCHIVE = ROOT/"history/map_near"
BASE = "fd9389a9d0b12dc4c80a16f95a102e664b193260d9883a84b2e5c905b9be1cca"
TARGET = "86acd7ed806ba071b7a0a34b43a9a8ef5241c816c21f9ea624c6a96401c3a4ab"
GROUPS = {group:(names,tuple(seed+20000000 for seed in seeds))
          for group,(names,seeds) in writer.GROUPS.items()}
EXTRA = ("edge-four","edge-five","tag-displaced","tag-break","tag-mix")
CALLERS,PEERS = writer.CALLERS,writer.PEERS
original_cases,original_description = writer.cases,writer.describe


def fresh(label):
    require(label in EXTRA,"unknown probe case")
    rng = Random(4983141)
    raw = bytearray(b"pad")
    capacity = 131072
    table = {}
    queries = []
    for i in range(65535):
        if label.startswith("edge-"):
            width = 4 if label=="edge-four" else 5
            k = capacity-width+i%(width+2)*capacity
            a,b = k,capacity-width+16*capacity
        else:
            # Occupy home zero before the zero key, then displace one more key.
            k = (capacity,0,2*capacity,3+i%2048)[i%4]
            a,b = 0,capacity
            if label=="tag-break" and i==32767:
                b = 2*capacity
            if label=="tag-mix":
                a,b = rng.choice((0,capacity,2*capacity)),rng.randrange(4096)
        v = 0 if k==0 else rng.getrandbits(32)
        table[k] = v
        raw.extend(pack("<IIII",k,v,a,b))
        queries.extend((a,b))
    vector = generate.vector(label,"hash_map_lookup",raw,offset=3)
    expected = b"\0"+b"".join(pack("<BI",q in table,table.get(q,0)) for q in queries)
    require(expected==oracle.answer(vector.operation,vector.packet),"map oracle disagreement")
    return vector,expected


@cache
def cases():
    extra = {k:fresh(k) for k in EXTRA}
    return original_cases() | {(m,k):pair for m in images.MODES for k,pair in extra.items()}


def check_programs(programs):
    old = json.loads((writer.ARCHIVE/"programs.json").read_bytes())["inputs"]["programs"]
    prior = json.loads((ROOT/"history/checksum.json").read_bytes())["inputs"]["cases"]
    require(programs.keys()==old.keys(),"wrong program inventory")
    for mode in images.MODES:
        p = mode+"/"
        for peer in PEERS:
            require(programs[p+peer]==old[p+peer],"changed peer")
        for name,(base,copy) in CALLERS.items():
            new,before = programs[p+name],programs[p+base]
            require(new==programs[p+copy] and new["source"]==before["source"]==old[p+name]["source"]
                    and new["image"]!=before["image"],"wrong control or source")
            if mode=="process":
                case = "scalar" if name=="Slop" else "batch"
                require(before["image"]==prior[case]["programs"]["Slop"]["sha256"],"wrong baseline")


def describe(root):
    meta = original_description(root)
    meta["modules"]["map_near.py"] = digest(Path(__file__).read_bytes())
    return meta


def configured():
    # Scope the case list and source pins to this single-process run. The
    # historical collector and estimator remain byte-identical for replay.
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
    root = args.work.resolve() if args.work else None
    with configured():
        if args.action in ("build","collect"):
            writer.build(root,args.prior.resolve(),images.PROJECT)
            describe(root)
            if args.action=="collect":
                writer.collect(root,args.cpu)
        elif args.action=="export":
            writer_results.export(root,args.archive,args.cpu)
        else:
            meta = json.loads((args.archive/"programs.json").read_bytes())["inputs"]
            require(meta["modules"]["map_near.py"]==digest(Path(__file__).read_bytes()),"changed collector")
            if args.action=="verify":
                require(root is not None,"supply the rebuilt programs")
            writer_results.replay(args.archive,root if args.action=="verify" else None)
