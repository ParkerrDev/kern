"""Collect or replay the scalar x86-64 four-slot search comparison."""
import argparse
from functools import cache
import json
from pathlib import Path
from unittest.mock import patch

from . import ROOT, digest, images, map_near, map_spans, map_writer as writer, writer_results
from ..contract import require

ARCHIVE = ROOT/"history/map_quads"
BASE = "7c9380cafabe7a92a2c6f71f8b73f10dc38c2af1e24fd729bcc2e2f486b5f18f"
TARGET = "495837457b813a870fe0ec100aeb787bd3905359fffae0cfc77e5f85640c0c69"
GROUPS = {
    "scalar":(("Slop","Prior","Check","Clang"),(78129121,79385713)),
    "peers":(("Slop","Check","GCC","Rust"),(81715733,83614141)),
}
BUILDS = ("Slop","Prior","Check")
PEERS = writer.PEERS
NAMES = (*BUILDS,*PEERS)
EXTRA = ("10","11","12","14","18","19","62","66")
original_description = writer.describe


@cache
def cases():
    new = {k:map_spans.collision_case(k) for k in EXTRA}
    previous = map_near.cases()
    extra = {(m,k):pair for m in images.MODES for k,pair in new.items()}
    require(previous.keys().isdisjoint(extra),"duplicate collision case")
    return previous | extra


def check_programs(programs):
    old = json.loads((map_near.ARCHIVE/"programs.json").read_bytes())["inputs"]["programs"]
    require(programs.keys()=={m+"/"+n for m in images.MODES for n in NAMES},"unexpected program")
    for mode in images.MODES:
        p = mode+"/"
        for peer in PEERS:
            require(programs[p+peer]==old[p+peer],"changed peer")
        before,after = programs[p+"Prior"],programs[p+"Slop"]
        require(before==old[p+"Slop"] and after==programs[p+"Check"] and
                before["source"]==after["source"] and before["image"]!=after["image"],
                "wrong prior program, control or source")


def describe(root):
    meta = original_description(root)
    for name in ("map_quads.py","map_near.py","map_spans.py"):
        meta["modules"][name] = digest((ROOT/name).read_bytes())
    return meta


def configured():
    # Reuse the pinned estimator and counter protocol in one process. Only
    # scalar callers contain the changed helper. Both batch images are stable.
    return patch.multiple(writer,BASE=BASE,TARGET=TARGET,GROUPS=GROUPS,BLOCKS=48,
                          BUILDS=BUILDS,NAMES=NAMES,cases=cases,describe=describe,
                          check_programs=check_programs)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("build","collect","export","verify","replay"))
    cli.add_argument("--work",type=Path)
    cli.add_argument("--archive",type=Path,default=ARCHIVE)
    cli.add_argument("--prior",type=Path)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    if args.action!="replay" and args.work is None:
        cli.error("supply --work")
    if args.action in ("collect","export") and args.cpu is None:
        cli.error("supply --cpu")
    root = args.work.resolve() if args.work else None
    with configured():
        if args.action in ("build","collect"):
            if args.prior is None:
                cli.error("supply --prior")
            writer.build(root,args.prior.resolve(),images.PROJECT)
            describe(root)
            if args.action=="collect":
                writer.collect(root,args.cpu)
        elif args.action=="export":
            writer_results.export(root,args.archive,args.cpu)
        else:
            meta = json.loads((args.archive/"programs.json").read_bytes())["inputs"]
            for name in ("map_quads.py","map_near.py","map_spans.py"):
                require(meta["modules"][name]==digest((ROOT/name).read_bytes()),"changed collector")
            writer_results.replay(args.archive,root if args.action=="verify" else None)


if __name__=="__main__":
    main()
