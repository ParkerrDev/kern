"""Replay replies and both timing boundaries for native comparison studies."""
import argparse
import json
import lzma
from pathlib import Path

from . import ROOT, canonical, comparison_wall, digest, lookahead
from . import mask_replay, pair_replay, triple_replay
from ..contract import require

DEST = ROOT/"history/lookahead"


def bind(name,report,plan=lookahead):
    study = plan.STUDIES[name]
    meta = report["inputs"]
    require([r["seed"] for r in report["observations"]]==list(study.SEEDS),"wrong seeds")
    require(meta["programs"].keys()=={"prepared/"+k for k in plan.IMAGES},"different program set")
    for key,value in plan.IMAGES.items():
        require(meta["programs"]["prepared/"+key]["image"]==value,"changed "+key+" image")
    for key,value in plan.provenance().items():
        require(meta[key]==value,"different "+key)
    return {k:v for k,v in meta.items() if k!="cases"}


def export_one(folder,dest,name,plan=lookahead):
    study = plan.STUDIES[name]
    run = folder/name
    raw = (run/"results.json").read_bytes()
    report = json.loads(raw)
    bind(name,report,plan)
    for key,item in report["inputs"]["programs"].items():
        require(digest((run/key/"program").read_bytes())==item["image"],"executable drift")
    with lzma.open(dest/(name+".xz"),"xb",preset=2) as samples:
        for seed,note in zip(study.SEEDS,report["observations"],strict=True):
            triple_replay.export_run(run,study,report,seed,note,samples)
    (dest/(name+".json")).write_bytes(raw)
    return process(dest,name,plan)


def process(folder,name,plan=lookahead):
    with lzma.open(folder/(name+".xz"),"rb") as stream:
        result = comparison_wall.read_study(stream,name,plan.STUDIES[name],folder)
        require(not stream.read(1),"extra schedule")
    return result


def receipt(folder,plan=lookahead):
    return {name:pair_replay.files(folder,name) for name in plan.STUDIES}


def finish(folder,dest,results,plan=lookahead):
    require(results.keys()==plan.STUDIES.keys(),"missing process timings")
    with lzma.open(dest/"wall.json.xz","xb",preset=2) as out:
        out.write(canonical(results))
    hosts = pair_replay.host_summaries(folder,names=plan.STUDIES)
    for name,data in (("receipts",receipt(dest,plan)),("hosts",hosts)):
        (dest/(name+".json")).write_text(json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+"\n")


def load(folder,plan=lookahead):
    require(receipt(folder,plan)==json.loads((folder/"receipts.json").read_bytes()),"changed raw observations")
    outer = json.loads(lzma.decompress((folder/"wall.json.xz").read_bytes()))
    require(outer.keys()==plan.STUDIES.keys(),"different study set")
    inner = {}
    shared = None
    for name,report in outer.items():
        inner[name] = comparison_wall.paired(report,name,folder)
        details = bind(name,inner[name],plan)
        if shared is None:
            shared = details
        require(details==shared,"different tool or program")
    return inner,outer


def replay(folder,clock,plan=lookahead):
    inner,outer = load(folder,plan)
    for name,study in plan.STUDIES.items():
        if clock!="process":
            with lzma.open(folder/(name+".xz"),"rb") as stream:
                mask_replay.program_replay(stream,inner[name],study)
                require(not stream.read(1),"extra marker samples")
            print(name,"answers and marker estimates matched",flush=True)
        if clock!="markers":
            require(outer[name]==process(folder,name,plan),"different process estimates")
            print(name,"process estimates matched",flush=True)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--export",nargs=2,type=Path,metavar=("RUN","DEST"))
    cli.add_argument("--clock",choices=("markers","process","both"),default="both")
    study = cli.add_mutually_exclusive_group()
    study.add_argument("--input-pages",action="store_true")
    study.add_argument("--split-hints",action="store_true")
    args = cli.parse_args()
    plan,dest = lookahead,DEST
    if args.input_pages:
        from . import input_pages
        plan,dest = input_pages,ROOT/"history/input_pages"
    if args.split_hints:
        from . import split_hints
        plan,dest = split_hints,split_hints.DEST
    if args.export:
        folder,dest = args.export
        dest.mkdir(parents=True)
        results = {name:export_one(folder,dest,name,plan) for name in plan.STUDIES}
        finish(folder,dest,results,plan)
    replay(dest,args.clock,plan)
