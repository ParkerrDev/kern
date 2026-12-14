"""Bind the partial-window study to the three repeated comparisons and replay all four."""
import argparse
import json
import lzma
from pathlib import Path

from . import ROOT, argument_replay, digest, mask_replay, pair_edges, triple_replay
from ..contract import require

HISTORY = ROOT/"history/pairs"
PROFILES = ("full","early")


def edge_files(folder):
    return {name:digest((folder/name).read_bytes()) for name in ("edges.json","edges.xz")}


def bind(folder):
    windows = json.loads((folder/"windows.json").read_bytes())["inputs"]
    report = json.loads((folder/"edges.json").read_bytes())
    edges = report["inputs"]
    for field in ("programs","libc","tools","prior"):
        require(edges[field]==windows[field],"different window inputs")
    require(edges["study"]==digest(Path(pair_edges.__file__).read_bytes()),"different edge study")
    return report


def export(folder,dest):
    argument_replay.export(folder,dest)
    root = folder/"edges"
    (dest/"edges.json").write_bytes((root/"results.json").read_bytes())
    report = bind(dest)
    for key,record in report["inputs"]["programs"].items():
        require(digest((root/key/"program").read_bytes())==record["image"],"changed edge program")
    with lzma.open(dest/"edges.xz","xb",preset=2) as out:
        for seed,notes in zip(pair_edges.SEEDS,report["observations"],strict=True):
            triple_replay.export_run(root,pair_edges,report,seed,notes,out)
    receipt = dest/"receipts.json"
    data = json.loads(receipt.read_bytes())
    data["edges"] = edge_files(dest)
    receipt.write_text(json.dumps(data,sort_keys=True,indent=2)+"\n")


def replay(folder):
    receipt = json.loads((folder/"receipts.json").read_bytes())
    require(receipt["edges"]==edge_files(folder),"changed partial-window samples")
    report = bind(folder)
    argument_replay.replay(folder)
    with lzma.open(folder/"edges.xz","rb") as source:
        mask_replay.program_replay(source,report,pair_edges)
        require(not source.read(1),"trailing partial-window samples")
    print("edges answers, intervals and verdicts matched")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--export",nargs=2,metavar=("RUN","DEST"),type=Path)
    args = cli.parse_args()
    if args.export:
        export(*args.export)
        replay(args.export[1])
    else:
        for profile in PROFILES:
            print(profile,flush=True)
            replay(HISTORY/profile)
