"""Check all four prior scalar timing regressions against both published builds."""
import argparse
import json
import lzma
from pathlib import Path
from shutil import copy
import subprocess
from unittest.mock import patch

from . import canonical, digest, images, map_probe, map_resolve, map_writer, scalar_slots
from . import bounded_replay, two_fields, writer_results, scan_checks
from ..contract import require

LABELS = ("edge-four","edge-five","long-run","tail-seven")
NAMES = ("Slop","Check","Prior","Earlier")
SEEDS = (103181333,104508847)
BLOCKS = 72


def cases():
    return {key:pair for key,pair in map_resolve.cases().items() if key[1] in LABELS}


def inputs(programs):
    previous = json.loads((map_probe.ARCHIVE/"programs.json").read_bytes())["inputs"]["programs"]
    map_resolve.check_programs(programs)
    jobs = {}
    for mode in images.MODES:
        p = mode+"/"
        for name in NAMES:
            jobs[p+name] = previous[p+"Prior"] if name=="Earlier" else programs[p+name]
        jobs[p+"Kern"] = jobs[p+"Slop"]
    return dict(programs=jobs,script=digest(Path(__file__).read_bytes()),blocks=BLOCKS,
                cases={k:[digest(v.packet),digest(a)] for (_,k),(v,a) in cases().items()})


def collect(work,previous,root,cpu):
    with map_resolve.configured():
        meta = inputs(map_resolve.describe(work)["programs"])
    root.mkdir()
    for mode in images.MODES:
        for name in NAMES:
            out = root/mode/("Kern" if name=="Slop" else name)/"program"
            out.parent.mkdir(parents=True)
            if name=="Earlier":
                src = work/mode/"Slop/kernels.kn"
                subprocess.run([previous,"build",src,*images.KERN,"-o",out],check=True,timeout=30)
            else:
                copy(work/mode/name/"program",out)
            require(digest(out.read_bytes())==meta["programs"][mode+"/"+name]["image"],"changed image")
    scalar_slots.collect(root,cases(),SEEDS,meta,cpu,False)
    rows = [json.loads(writer_results.sample(root,seed,meta)) for seed in SEEDS]
    observations = [scan_checks.conditions(root/str(seed)/"host.json") for seed in SEEDS]
    return dict(inputs=meta,rows=rows,observations=observations)


def score(data):
    runs = []
    for seed,rows,obs in zip(SEEDS,data["rows"],data["observations"],strict=True):
        require(digest(canonical(rows))==obs["samples"],"changed regression sample")
        runs.append(bounded_replay.estimate(two_fields.pairs(rows,cases(),seed),seed))
    cells = {key:[run[key] for run in runs] for key in runs[0]}
    raw = {key:two_fields.verdict(values) for key,values in cells.items()}
    verdicts = {key:value if raw[key.rsplit("/",1)[0]+"/Check"]=="open" else "open"
                for key,value in raw.items()}
    return dict(cells=cells,verdicts=verdicts)


def replay(path,programs):
    data = json.loads(lzma.decompress(path.read_bytes()))
    require(data["inputs"]==inputs(programs),"wrong regression programs")
    with patch.object(map_writer,"BLOCKS",BLOCKS),map_writer.schedule(NAMES):
        require(score(data)==data["report"],"changed regression estimate")
    return data["report"]


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--work",type=Path)
    cli.add_argument("--previous",type=Path,help="cross compiler from dc733f4")
    cli.add_argument("--cpu",type=int)
    cli.add_argument("--archive",type=Path,default=map_resolve.ARCHIVE)
    args = cli.parse_args()
    path = args.archive/"regression.xz"
    if args.work:
        if args.previous is None or args.cpu is None:
            cli.error("supply --previous and --cpu")
        root = args.work.resolve()
        with patch.object(map_writer,"BLOCKS",BLOCKS),map_writer.schedule(NAMES):
            data = collect(root,args.previous.resolve(),root/"regression",args.cpu)
            data["report"] = score(data)
        with path.open("xb") as stream:
            stream.write(lzma.compress(canonical(data),preset=2))
        with map_resolve.configured():
            programs = map_resolve.describe(root)["programs"]
    else:
        programs = json.loads((args.archive/"programs.json").read_bytes())["inputs"]["programs"]
    print(json.dumps(replay(path,programs)["verdicts"],sort_keys=True))
