"""Replay comparison studies that share the same prepared executables."""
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
GROUPS = ROOT/"history/groups"
PHASE = ROOT/"history/phase"
RANGES = ROOT/"history/ranges"


def extra_studies(groups=False,ranges=False):
    studies = {"edges":pair_edges}
    if groups or ranges:
        # Older source snapshots predate this study.
        from . import group_records
        studies["groups"] = group_records
    if ranges:
        from . import range_records
        studies["ranges"] = range_records
    return studies


def files(folder,name):
    return {f:digest((folder/f).read_bytes()) for f in (name+".json",name+".xz")}


def bind(folder,name,study):
    windows = json.loads((folder/"windows.json").read_bytes())["inputs"]
    report = json.loads((folder/(name+".json")).read_bytes())
    inputs = report["inputs"]
    for field in ("programs","libc","tools","prior"):
        require(inputs[field]==windows[field],"different window inputs")
    require(inputs["study"]==digest(Path(study.__file__).read_bytes()),"different "+name+" study")
    return report


def export(folder,dest,groups=False,ranges=False):
    argument_replay.export(folder,dest)
    receipt = dest/"receipts.json"
    data = json.loads(receipt.read_bytes())
    for name,study in extra_studies(groups,ranges).items():
        root = folder/name
        (dest/(name+".json")).write_bytes((root/"results.json").read_bytes())
        report = bind(dest,name,study)
        for key,record in report["inputs"]["programs"].items():
            require(digest((root/key/"program").read_bytes())==record["image"],"changed "+name+" program")
        with lzma.open(dest/(name+".xz"),"xb",preset=2) as out:
            for seed,notes in zip(study.SEEDS,report["observations"],strict=True):
                triple_replay.export_run(root,study,report,seed,notes,out)
        data[name] = files(dest,name)
    receipt.write_text(json.dumps(data,sort_keys=True,indent=2)+"\n")


def host_summaries(folder,groups=False,ranges=False):
    """Publish aggregate sensor readings. Keep process records on the measurement host."""
    rows = {}
    for study in (*argument_replay.STUDIES,*extra_studies(groups,ranges)):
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


def replay(folder,groups=False,ranges=False):
    receipt = json.loads((folder/"receipts.json").read_bytes())
    require(("groups" in receipt)==(groups or ranges) and ("ranges" in receipt)==ranges,
            "wrong comparison study set")
    argument_replay.replay(folder)
    for name,study in extra_studies(groups,ranges).items():
        require(receipt[name]==files(folder,name),"changed "+name+" samples")
        report = bind(folder,name,study)
        with lzma.open(folder/(name+".xz"),"rb") as source:
            mask_replay.program_replay(source,report,study)
            require(not source.read(1),"trailing "+name+" samples")
        print(name,"answers, intervals and verdicts matched",flush=True)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--strided",action="store_true",help="replay the strided comparison loop")
    mode.add_argument("--export",nargs=2,metavar=("RUN","DEST"),type=Path)
    mode.add_argument("--hosts",type=Path,metavar="RUN",help="export audited host summaries")
    cli.add_argument("--groups",action="store_true",help="include additional distributions or replay both adaptive builds")
    cli.add_argument("--ranges",action="store_true",help="include the wider record distributions")
    args = cli.parse_args()
    if sum((args.groups,args.ranges,args.strided))>1:
        cli.error("choose one comparison revision")
    if args.export:
        export(*args.export,groups=args.groups,ranges=args.ranges)
        replay(args.export[1],groups=args.groups,ranges=args.ranges)
    elif args.hosts:
        print(json.dumps(host_summaries(args.hosts,groups=args.groups,ranges=args.ranges),sort_keys=True,indent=2,allow_nan=False))
    elif args.ranges:
        replay(RANGES,ranges=True)
    elif args.groups:
        for profile in (GROUPS,PHASE):
            print(profile.name,flush=True)
            replay(profile,groups=True)
    elif args.strided:
        replay(STRIDED)
    else:
        for profile in PROFILES:
            print(profile,flush=True)
            replay(HISTORY/profile)
