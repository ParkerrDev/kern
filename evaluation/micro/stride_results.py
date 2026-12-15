"""Archive and replay timings, user instructions and memory for strided map reads."""
import argparse
import csv
import gzip
import io
import json
import lzma
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace

from . import bounded_replay, canonical, digest, images, map_pairs, map_resources as memory, map_spans, map_stride as study
from . import mask_replay, private_replay, scan_checks, stride_counts as counters
from .map_scalar_results import ranges
from ..contract import require


def normalized(root):
    # Assembler debug data includes absolute paths. Leave all original
    # files untouched and compare the executable bytes independently.
    result = {}
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        out = Path(tmp)/"image"
        for name in study.TOOLS:
            subprocess.run(["objcopy","--strip-debug",root/name/"slop-cross",out],check=True,timeout=30)
            result[name] = digest(out.read_bytes())
    return result


def check_inputs(meta):
    require(meta["blocks"]==map_spans.BLOCKS and meta["compilers"].keys()==set(study.TOOLS) and
            meta["compilers"]["Prior"]["sources"]==study.BASE and
            meta["compilers"]["Slop"]["sources"]==study.TARGET,"wrong compiler or schedule")
    previous = json.loads((map_pairs.ARCHIVE/"programs.json").read_bytes())["inputs"]
    require(meta["modules"]["map_stride.py"]==digest(Path(study.__file__).read_bytes()),"different collector")
    require(set(meta["cases"])==set(previous["cases"])|set(study.EXTRA) and
            all(meta["cases"][k]==v for k,v in previous["cases"].items()),"changed case inventory")
    programs = meta["programs"]
    require(programs.keys()=={m+"/"+n for m in images.MODES for n in study.NAMES},"wrong program inventory")
    for mode in images.MODES:
        row = {n:programs[mode+"/"+n] for n in study.NAMES}
        require(row["Check"]==row["Slop"],"different control")
        require(len({row[n]["image"] for n in study.TOOLS})==3 and
                len({row[n]["source"] for n in study.TOOLS})==1,"wrong reader comparison")
        for n in (*study.PEERS,"Prior","Scalar"):
            old = {"Prior":"batch","Scalar":"Slop"}.get(n,n)
            require(row[n]==previous["programs"][mode+"/"+old],"different baseline")


def decision(reports,key,peer):
    if any(report["verdicts"][key+"Check"]!="open" for report in reports.values()):
        return "open"
    outcomes = {r["verdicts"][key+peer] for r in reports.values() if key+peer in r["verdicts"]}
    require(outcomes,"missing comparison")
    return outcomes.pop() if len(outcomes)==1 else "open"


def table(data):
    reports = data["reports"]
    instructions = data["instructions"]["values"]
    resources = data["memory"]["values"]
    limits = memory.bounds(data["memory"]["controls"])
    out = io.StringIO()
    writer = csv.writer(out,lineterminator="\n")
    writer.writerow(["mode","case","group","peer","raw","readers_copy","peers_copy","time",
                     "ratio1","low1","high1","ratio2","low2","high2","min","max","peer_min","peer_max",
                     "instructions","peak_kib","minor_faults"])
    for mode,label in sorted(study.cases()):
        key = mode+"/"+label+"/"
        same = [reports[g]["verdicts"][key+"Check"] for g in study.GROUPS]
        for group,(names,_) in study.GROUPS.items():
            row = reports[group]
            for peer in names[1:]:
                raw = row["verdicts"][key+peer]
                result = decision(reports,key,peer)
                times = [f"{x[col]:.6f}" for x in row["measurements"][key+peer] for col in ("ratio","low","high")]
                hw = [""]*7
                if mode=="process":
                    case = "run/"+label
                    hw = [*ranges(instructions,case,peer),
                          *(memory.direction(resources,case,peer,f,limits) for f in (0,1))]
                writer.writerow([mode,label,group,peer,raw,*same,result,*times,*hw])
    return out.getvalue()


def validate(data):
    meta = data["inputs"]
    check_inputs(meta)
    require(data["bounded"]==digest(Path(bounded_replay.__file__).read_bytes()) and
            data["analysis"]==digest(Path(__file__).read_bytes()) and
            data["inputs_sha256"]==digest(canonical(meta)),"changed measurement inputs")
    stamps = data["normalized"]
    require(stamps.keys()==set(study.TOOLS) and len(set(stamps.values()))==len(stamps) and
            all(len(bytes.fromhex(s))==32 for s in stamps.values()),"wrong compiler image inventory")
    for kind in ("instructions","memory"):
        counters.validate(data[kind],meta,kind)
    require(data["reports"].keys()==study.GROUPS.keys(),"different groups")
    for group,(_,seeds) in study.GROUPS.items():
        report = data["reports"][group]
        require(set(report["host"])==set(map(str,seeds)) and
                [o["seed"] for o in report["observations"]]==list(seeds),"different schedules")
        for obs in report["observations"]:
            host = report["host"][str(obs["seed"])]
            require(all(host[k]==v for k,v in obs.items() if k!="seed"),"changed observation")


def export(root,folder,cpu):
    require(not folder.exists(),"choose a new archive directory")
    meta = study.describe(root)
    check_inputs(meta)
    data = dict(inputs=meta,inputs_sha256=digest(canonical(meta)),normalized=normalized(root),
                analysis=digest(Path(__file__).read_bytes()),bounded=digest(Path(bounded_replay.__file__).read_bytes()),
                reports={})
    folder.mkdir(parents=True)
    for kind in ("instructions","memory"):
        data[kind] = counters.collect(root,meta,kind,cpu)
        counters.validate(data[kind],meta,kind)
        require(study.describe(root)==meta,"input drift during counters")
        print(kind,"collected",flush=True)
    aliases = {m+"/Kern":meta["programs"][m+"/Slop"] for m in images.MODES}
    with lzma.open(folder/"samples.xz","xb",preset=2) as stream:
        for group,(_,seeds) in study.GROUPS.items():
            path = root/group
            row = json.loads((path/"results.json").read_bytes())
            require(row.pop("inputs")==dict(meta,programs=meta["programs"] | aliases),"different timing inputs")
            row["host"] = {}
            for seed in seeds:
                run = path/str(seed)
                row["host"][str(seed)] = scan_checks.conditions(run/"host.json")
                raw = gzip.decompress((run/"samples.gz").read_bytes())
                require(len(raw)<private_replay.PROGRAM_LIMIT and b"\n" not in raw,"invalid sample format")
                stream.write(raw+b"\n")
            data["reports"][group] = row
    data["sha256"] = digest((folder/"samples.xz").read_bytes())
    validate(data)
    (folder/"programs.json").write_text(json.dumps(data,sort_keys=True,indent=2)+"\n")
    (folder/"comparisons.csv").write_text(table(data))


def replay(folder,root=None,reference=False):
    data = json.loads((folder/"programs.json").read_bytes())
    validate(data)
    require(data["sha256"]==digest((folder/"samples.xz").read_bytes()),"different archive")
    require((folder/"comparisons.csv").read_text()==table(data),"different comparison table")
    if root:
        meta = study.describe(root)
        check_inputs(meta)
        require(meta["programs"]==data["inputs"]["programs"] and normalized(root)==data["normalized"],
                "changed program or compiler outside debug records")
        print("Reproduced all task images and compiler images without debug records.")
        return
    with lzma.open(folder/"samples.xz","rb") as stream:
        for group,(names,seeds) in study.GROUPS.items():
            with map_spans.schedule(names):
                spec = SimpleNamespace(SEEDS=seeds,programs=study.cases)
                check = mask_replay.program_replay if reference else bounded_replay.replay
                check(stream,dict(data["reports"][group],inputs=data["inputs"]),spec)
            print(group,"replayed",flush=True)
        require(stream.read(1)==b"","extra measurements")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--work",type=Path)
    cli.add_argument("--archive",type=Path,default=study.ARCHIVE)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--collect",type=int,metavar="CPU")
    mode.add_argument("--verify-build",type=Path,metavar="WORK")
    mode.add_argument("--reference",action="store_true",help="use the original full bootstrap matrices")
    args = cli.parse_args()
    if args.collect is not None:
        require(args.work,"provide timing inputs")
        export(args.work.resolve(),args.archive,args.collect)
    replay(args.archive,args.verify_build,args.reference)
