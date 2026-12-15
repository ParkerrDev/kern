"""Compare both map callers with direct zero replacement and bounded neighbor reads."""
import argparse
from functools import cache
import json
from pathlib import Path
from random import Random
from struct import pack
from unittest.mock import patch

from . import ROOT, digest, generate, images, map_quads, map_near, map_writer as writer
from . import oracle, store_offset, writer_results
from ..contract import require

ARCHIVE = ROOT/"history/map_tag"
BASE = "f4d42ac1271f5182e59d3c49f6c7a5e55912774cdcd72f0f244f8546d492121a"
TARGET = "bfaa9074700be0ea42f065f921e2102811b81e915b45bde192b92494ae185a45"
GROUPS = {group:(names,tuple(seed+81000000 for seed in seeds))
          for group,(names,seeds) in writer.GROUPS.items()}
EXTRA = ("wrap-tag","wrap-far","zero-update","zero-deep")
CALLERS,PEERS = writer.CALLERS,writer.PEERS
original_description = writer.describe


def fresh(label):
    """Wrap at the final home or displace zero past an occupied prefix."""
    require(label in EXTRA,"unknown tagged map case")
    rng = Random(6021589)
    raw = bytearray(b"pad")
    cap = 131072
    table,queries = {},[]
    if label.startswith("wrap"):
        keys = (0,cap-1,2*cap-1,3*cap-1)
        last = keys[2] if label=="wrap-tag" else keys[3]
    else:
        depth = 1 if label=="zero-update" else 9
        keys = tuple(cap*j for j in range(1,depth+1))+(0,(depth+1)*cap)
        last = keys[-1]
    for i in range(65535):
        k = keys[i%len(keys)]
        v = 0 if k==0 and i//len(keys)%2==0 else rng.getrandbits(32)
        a = 0 if i%3 else last
        b = rng.choice((last,keys[1],cap+421))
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
    previous = map_quads.cases()
    require(all((m,k) not in previous for m in images.MODES for k in new),"duplicate case")
    return previous | {(m,k):pair for m in images.MODES for k,pair in new.items()}


def check_programs(programs):
    def inputs(folder):
        return json.loads((folder/"programs.json").read_bytes())["inputs"]["programs"]
    scalar,batch = inputs(store_offset.ARCHIVE),inputs(map_near.ARCHIVE)
    require(programs.keys()==batch.keys(),"wrong program inventory")
    for mode in images.MODES:
        p = mode+"/"
        for peer in PEERS:
            require(programs[p+peer]==scalar[p+peer]==batch[p+peer],"changed peer")
        for name,(prior,copy) in CALLERS.items():
            base = scalar if name=="Slop" else batch
            new,before = programs[p+name],programs[p+prior]
            require(before==base[p+name] and new==programs[p+copy] and
                    new["source"]==before["source"] and new["image"]!=before["image"],
                    "wrong baseline, source or duplicate")


def describe(root):
    meta = original_description(root)
    for name in ("map_tag.py","map_near.py","map_spans.py","map_quads.py"):
        meta["modules"][name] = digest((ROOT/name).read_bytes())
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
