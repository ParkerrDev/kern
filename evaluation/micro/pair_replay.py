"""Bind the partial-window study to the three repeated comparisons and replay all four."""
import argparse
import json
import lzma
from pathlib import Path

from . import ROOT, argument_replay, digest, mask_replay, pair_edges, triple_replay
from ..contract import require
from ..observe.report import audit

HISTORY = ROOT/"history/pairs"
PROFILES = ("full","early")
STRIDED = ROOT/"history/strided"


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


def host_summaries(folder):
    """Publish aggregate sensor readings. Keep process records on the measurement host."""
    rows = {}
    for study in ("windows","records","fields","edges"):
        root = folder/("windows-run" if study=="windows" else study)
        report = json.loads((root/"results.json").read_bytes())
        collected = []
        for note in report["observations"]:
            host = audit(root/str(note["seed"])/"host.json")
            meta = host["metadata"]
            require(meta==dict(inputs=report["inputs"],seed=note["seed"],cpu=note["cpu"],
                               samples=note["samples"]),"different host observation")
            clock = host["observer"]
            collected.append(dict(samples=meta["samples"], readings=host["samples"],
                gaps=host["gaps"], risks=host["risks"], trace_sha256=host["trace_sha256"],
                interval_ms=clock["interval_ms"], smallest_step_ns=clock["smallest_observed_step_ns"],
                observer_cpus=clock["affinity"], observer_core_pct=host["window"]["observer_core_pct"],
                metrics=host["metrics"]))
        rows[study] = collected
    return rows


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
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--strided",action="store_true",help="replay the strided comparison loop")
    mode.add_argument("--export",nargs=2,metavar=("RUN","DEST"),type=Path)
    mode.add_argument("--hosts",type=Path,metavar="RUN",help="export audited host summaries")
    args = cli.parse_args()
    if args.export:
        export(*args.export)
        replay(args.export[1])
    elif args.hosts:
        print(json.dumps(host_summaries(args.hosts),sort_keys=True,indent=2,allow_nan=False))
    elif args.strided:
        replay(STRIDED)
    else:
        for profile in PROFILES:
            print(profile,flush=True)
            replay(HISTORY/profile)
