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
SWITCHES = ROOT/"history/switches"
SPREAD = ROOT/"history/spread"
LOCALITY = ROOT/"history/locality"
SHORT_MASKS = ROOT/"history/short_masks"
SUFFIX_RETRY = ROOT/"history/suffix_retry"
SELECTED_WORD = ROOT/"history/selected_word"
COPY_TILES = ROOT/"history/copy_tiles"
PREFIX_HINTS = ROOT/"history/prefix_hints"


def extra_studies(revision=None):
    # Source archives for earlier revisions lack the later generators.
    has_offsets = revision in (LOCALITY,SHORT_MASKS,SUFFIX_RETRY,SELECTED_WORD,COPY_TILES,PREFIX_HINTS)
    sweep = revision in (SELECTED_WORD,COPY_TILES,PREFIX_HINTS)
    stride = revision==PREFIX_HINTS
    repeats = revision==SELECTED_WORD
    if revision==SPREAD or has_offsets:
        revision = SWITCHES
    studies = {"edges":pair_edges}
    if revision in (GROUPS,PHASE,RANGES,SWITCHES):
        from . import group_records
        studies["groups"] = group_records
    if revision in (RANGES,SWITCHES):
        from . import range_records
        studies["ranges"] = range_records
    if revision==SWITCHES:
        from . import switch_records
        studies["switches"] = switch_records
    if has_offsets:
        from . import offset_records
        studies["offsets"] = offset_records
    if sweep:
        from . import line_sweep
        studies["sweep"] = line_sweep
    if stride:
        from . import stride_lines
        studies["stride"] = stride_lines
    if repeats:
        studies["repeat"] = studies["switches"]
        studies["regroup"] = studies["groups"]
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


def export(folder,dest,revision=None):
    argument_replay.export(folder,dest)
    receipt = dest/"receipts.json"
    data = json.loads(receipt.read_bytes())
    for name,study in extra_studies(revision).items():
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


def host_summaries(folder,revision=None,*,names=None):
    """Publish aggregate sensor readings. Keep process records on the measurement host."""
    rows = {}
    if names is None:
        names = (*argument_replay.STUDIES,*extra_studies(revision))
    for study in names:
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


def replay(folder,revision=None):
    receipt = json.loads((folder/"receipts.json").read_bytes())
    require(set(receipt)=={"bytes","sha256",*extra_studies(revision)},
            "wrong comparison study set")
    argument_replay.replay(folder)
    for name,study in extra_studies(revision).items():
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
    revision = cli.add_mutually_exclusive_group()
    for flag,path,help_text in (
        ("groups",GROUPS,"include additional distributions or replay both adaptive builds"),
        ("ranges",RANGES,"include the wider record distributions"),
        ("switches",SWITCHES,"include repeated changes of mismatch position"),
        ("spread",SPREAD,"replay the stricter choice of comparison scan"),
        ("prefix-hints",PREFIX_HINTS,"replay both prefix endpoints and rotating strides"),
        ("copy-tiles",COPY_TILES,"replay disjoint copies in 16 KiB blocks"),
        ("selected-word",SELECTED_WORD,"replay comparisons using one word from the prefix"),
        ("suffix-retry",SUFFIX_RETRY,"replay comparisons that resume after an equal head"),
        ("short-masks",SHORT_MASKS,"replay the combined 24-byte equality mask"),
        ("locality",LOCALITY,"include matched record layouts with different starting offsets"),
    ):
        revision.add_argument("--"+flag,action="store_const",dest="study",const=path,help=help_text)
    args = cli.parse_args()
    if args.strided and args.study:
        cli.error("choose one comparison revision")
    if args.export:
        export(*args.export,revision=args.study)
        replay(args.export[1],args.study)
    elif args.hosts:
        print(json.dumps(host_summaries(args.hosts,args.study),sort_keys=True,indent=2,allow_nan=False))
    elif args.study==GROUPS:
        for profile in (GROUPS,PHASE):
            print(profile.name,flush=True)
            replay(profile,profile)
    elif args.study:
        replay(args.study,args.study)
    elif args.strided:
        replay(STRIDED)
    else:
        for profile in PROFILES:
            print(profile,flush=True)
            replay(HISTORY/profile)
