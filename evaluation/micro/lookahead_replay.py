"""Replay replies and both timing boundaries for the lookahead experiment."""
import argparse
import json
import lzma
from pathlib import Path

from . import ROOT, canonical, comparison_wall, digest, lookahead
from . import mask_replay, pair_replay, triple_replay
from ..contract import require

DEST = ROOT/"history/lookahead"


def bind(name,report):
    study = lookahead.STUDIES[name]
    meta = report["inputs"]
    require([r["seed"] for r in report["observations"]]==list(study.SEEDS),"wrong seeds")
    require(meta["programs"].keys()=={"prepared/"+k for k in lookahead.IMAGES},"different program set")
    for key,value in lookahead.IMAGES.items():
        require(meta["programs"]["prepared/"+key]["image"]==value,"changed "+key+" image")
    for key,value in lookahead.provenance().items():
        require(meta[key]==value,"different "+key)
    return {k:v for k,v in meta.items() if k!="cases"}


def export_one(folder,dest,name):
    study = lookahead.STUDIES[name]
    run = folder/name
    raw = (run/"results.json").read_bytes()
    report = json.loads(raw)
    bind(name,report)
    for key,item in report["inputs"]["programs"].items():
        require(digest((run/key/"program").read_bytes())==item["image"],"executable drift")
    with lzma.open(dest/(name+".xz"),"xb",preset=2) as samples:
        for seed,note in zip(study.SEEDS,report["observations"],strict=True):
            triple_replay.export_run(run,study,report,seed,note,samples)
    (dest/(name+".json")).write_bytes(raw)
    return process(dest,name)


def process(folder,name):
    with lzma.open(folder/(name+".xz"),"rb") as stream:
        result = comparison_wall.read_study(stream,name,lookahead.STUDIES[name],folder)
        require(not stream.read(1),"extra schedule")
    return result


def receipt(folder):
    return {name:pair_replay.files(folder,name) for name in lookahead.STUDIES}


def finish(folder,dest,results):
    require(results.keys()==lookahead.STUDIES.keys(),"missing process timings")
    with lzma.open(dest/"wall.json.xz","xb",preset=2) as out:
        out.write(canonical(results))
    hosts = pair_replay.host_summaries(folder,names=lookahead.STUDIES)
    for name,data in (("receipts",receipt(dest)),("hosts",hosts)):
        (dest/(name+".json")).write_text(json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+"\n")


def load(folder):
    require(receipt(folder)==json.loads((folder/"receipts.json").read_bytes()),"changed raw observations")
    outer = json.loads(lzma.decompress((folder/"wall.json.xz").read_bytes()))
    require(outer.keys()==lookahead.STUDIES.keys(),"different study set")
    inner = {}
    shared = None
    for name,report in outer.items():
        inner[name] = comparison_wall.paired(report,name,folder)
        details = bind(name,inner[name])
        if shared is None:
            shared = details
        require(details==shared,"different tool or program")
    return inner,outer


def replay(folder,clock):
    inner,outer = load(folder)
    for name,study in lookahead.STUDIES.items():
        if clock!="process":
            with lzma.open(folder/(name+".xz"),"rb") as stream:
                mask_replay.program_replay(stream,inner[name],study)
                require(not stream.read(1),"extra marker samples")
            print(name,"answers and marker estimates matched",flush=True)
        if clock!="markers":
            require(outer[name]==process(folder,name),"different process estimates")
            print(name,"process estimates matched",flush=True)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--export",nargs=2,type=Path,metavar=("RUN","DEST"))
    cli.add_argument("--clock",choices=("markers","process","both"),default="both")
    args = cli.parse_args()
    dest = DEST
    if args.export:
        folder,dest = args.export
        dest.mkdir(parents=True)
        results = {name:export_one(folder,dest,name) for name in lookahead.STUDIES}
        finish(folder,dest,results)
    replay(dest,args.clock)
