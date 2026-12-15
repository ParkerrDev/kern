"""Export and replay the paired scalar map comparisons and user instruction counts."""
import argparse
from collections import defaultdict
import csv
import gzip
import io
import json
import lzma
import os
from pathlib import Path
import shutil
from types import SimpleNamespace

from . import canonical, digest, images, map_scalar as study, map_spans, mask_replay
from . import private_replay, scan_checks, slot_counts
from .map_path_results import lower
from ..contract import require
from ..observe import Capture
from ..observe.report import audit

BUILDS = (*study.COMPILERS,"Check")
NAMES = (*BUILDS,*study.PEERS)


def jobs():
    for (mode,label),case in study.cases().items():
        if mode=="process":
            yield "run/"+label,NAMES,case
    for mode in images.MODES:
        yield "build/"+mode,BUILDS,None


def count(root,folder,meta,perf):
    events = set()
    values = defaultdict(list)
    for key,names,case in jobs():
        mode = "process" if case else key.split("/")[1]
        for i in range(slot_counts.ROUNDS):
            for name in (names if i%2==0 else names[::-1]):
                path = root/mode/name
                info = meta["programs"][mode+"/"+name]
                if case:
                    shutil.copy(path/"program",folder/"program")
                    require(digest((folder/"program").read_bytes())==info["image"],"changed process image")
                    cmd = ["./program",case[0].operation]
                else:
                    tool = "Slop" if name=="Check" else name
                    shutil.copy(root/tool/"slop-cross",folder/"compiler")
                    require(digest((folder/"compiler").read_bytes())==meta["compilers"][tool]["image"],
                            "changed compiler")
                    shutil.copyfile(path/"kernels.kn",folder/"task.kn")
                    require(digest((folder/"task.kn").read_bytes())==info["source"],"changed source")
                    (folder/"out").unlink(missing_ok=True)
                    cmd = ["./compiler","build","task.kn",*images.KERN,"-o","out"]
                event,value = slot_counts.measured(folder,perf,cmd,case)
                events.add(event)
                values[key+"/"+name].append(value)
                if not case:
                    require(digest((folder/"out").read_bytes())==info["image"],"changed output")
    require(len(events)==1,"different events")
    return events.pop(),dict(values)


def collect(root,meta,cpu):
    folder = root/"retired"
    folder.mkdir()
    perf = Path(shutil.which("perf"))
    host = folder/"host.json"
    saved = os.sched_getaffinity(0)
    require(cpu in saved,"CPU unavailable")
    try:
        with Capture(host,exclude=[cpu]) as record:
            os.sched_setaffinity(0,{cpu})
            with record.trial("user","instructions",0):
                event,values = count(root,folder,meta,perf)
            info = dict(cpu=cpu,event=event,inputs=digest(canonical(meta)),perf=digest(perf.read_bytes()),
                        script=digest(Path(__file__).read_bytes()),samples=digest(canonical(values)))
            record.metadata.update(info)
    finally:
        os.sched_setaffinity(0,saved)
    raw = audit(host)
    require(raw["metadata"]==info and raw["observer"]["target_cpus"]==[cpu] and
            raw["window"]["completed"] and len(raw["trials"])==1 and raw["trials"][0]["completed"],
            "incomplete count capture")
    return dict(info=info,host=scan_checks.conditions(host),values=values)


def check_inputs(meta):
    require(meta["compilers"]["Slop"]["sources"]==study.TARGET and
            meta["compilers"]["Prior"]["sources"]==study.BASE,"different compiler")
    require(meta["blocks"]==map_spans.BLOCKS,"different schedule")
    require(meta["modules"]["map_scalar.py"]==digest(Path(study.__file__).read_bytes()),"changed collector")
    previous = json.loads((map_spans.ARCHIVE/"programs.json").read_bytes())["inputs"]
    programs = meta["programs"]
    require(set(programs)=={m+"/"+n for m in images.MODES for n in (*NAMES,"batch")},"wrong program inventory")
    for mode in images.MODES:
        row = {n:programs[mode+"/"+n] for n in (*NAMES,"batch")}
        require(row["Slop"]==row["Check"],"different timing control")
        require(all(row[n]["source"]==row["Prior"]["source"] for n in BUILDS),"different task")
        for n in (*study.PEERS,"Prior","batch"):
            old = {"Prior":"Scalar","batch":"Reader"}.get(n,n)
            require(row[n]==previous["programs"][mode+"/"+old],"different reference")


def check_counts(data,meta):
    info,values = data["info"],data["values"]
    require(info["script"]==digest(Path(__file__).read_bytes()),"different analysis")
    require(info["inputs"]==digest(canonical(meta)),"different programs")
    require(info["cpu"]==data["host"]["cpu"] and
            info["samples"]==data["host"]["samples"]==digest(canonical(values)),"changed readings")
    require(set(values)=={k+"/"+n for k,names,_ in jobs() for n in names},"unexpected case")
    require(all(len(v)==slot_counts.ROUNDS and all(type(x) is int and x>0 for x in v) for v in values.values()),
            "invalid reading")


def ranges(values,key,peer):
    a,b,twin = (values[key+"/"+n] for n in ("Slop",peer,"Check"))
    verdict = lower(a,b) if lower(a,twin)=="open" else "open"
    return min(a),max(a),min(b),max(b),verdict


def decision(reports,key,peer):
    if reports["parts"]["verdicts"][key+"Check"]!="open":
        return "open"
    outcomes = {r["verdicts"][key+peer] for r in reports.values() if key+peer in r["verdicts"]}
    return outcomes.pop() if len(outcomes)==1 else "open"


def table(reports,values):
    out = io.StringIO()
    writer = csv.writer(out,lineterminator="\n")
    writer.writerow(["mode","case","group","peer","raw","identical","time","ratio1","low1","high1",
                     "ratio2","low2","high2","min","max","peer_min","peer_max","instructions"])
    for mode,label in sorted(study.cases()):
        key = mode+"/"+label+"/"
        same = reports["parts"]["verdicts"][key+"Check"]
        for group,(names,_) in study.GROUPS.items():
            row = reports[group]
            for peer in names[1:]:
                raw = row["verdicts"][key+peer]
                result = decision(reports,key,peer)
                times = [f"{x[col]:.6f}" for x in row["measurements"][key+peer] for col in ("ratio","low","high")]
                hw = ranges(values,"run/"+label,peer) if mode=="process" else [""]*5
                writer.writerow([mode,label,group,peer,raw,same,result,*times,*hw])
    return out.getvalue()


def export(root,folder,cpu):
    meta = study.describe(root)
    check_inputs(meta)
    hardware = collect(root,meta,cpu)
    check_counts(hardware,meta)
    require(meta==study.describe(root),"changed inputs during capture")
    folder.mkdir(parents=True)
    reports = {}
    aliases = {m+"/Kern":meta["programs"][m+"/Slop"] for m in images.MODES}
    with lzma.open(folder/"samples.xz","xb",preset=2) as stream:
        for group,(_,seeds) in study.GROUPS.items():
            path = root/group
            row = json.loads((path/"results.json").read_bytes())
            require(row.pop("inputs")==dict(meta,programs=meta["programs"] | aliases),"changed timing inputs")
            row["host"] = {}
            for seed in seeds:
                run = path/str(seed)
                row["host"][str(seed)] = scan_checks.conditions(run/"host.json")
                raw = gzip.decompress((run/"samples.gz").read_bytes())
                require(len(raw)<private_replay.PROGRAM_LIMIT and b"\n" not in raw,"invalid archive")
                stream.write(raw+b"\n")
            reports[group] = row
    data = dict(inputs=meta,reports=reports,hardware=hardware,sha256=digest((folder/"samples.xz").read_bytes()))
    (folder/"programs.json").write_text(json.dumps(data,sort_keys=True,indent=2)+"\n")
    (folder/"comparisons.csv").write_text(table(reports,hardware["values"]))


def replay(folder):
    data = json.loads((folder/"programs.json").read_bytes())
    meta = data["inputs"]
    check_inputs(meta)
    check_counts(data["hardware"],meta)
    require(data["sha256"]==digest((folder/"samples.xz").read_bytes()),"changed archive")
    require(data["reports"].keys()==study.GROUPS.keys(),"different groups")
    with lzma.open(folder/"samples.xz","rb") as stream:
        for group,(names,seeds) in study.GROUPS.items():
            report = data["reports"][group]
            require(set(report["host"])==set(map(str,seeds)),"different schedules")
            for obs in report["observations"]:
                host = report["host"][str(obs["seed"])]
                require(all(host[k]==v for k,v in obs.items() if k!="seed"),"changed observation")
            with map_spans.schedule(names):
                spec = SimpleNamespace(SEEDS=seeds,programs=study.cases)
                mask_replay.program_replay(stream,dict(report,inputs=meta),spec)
            print(group,"replayed",flush=True)
        require(stream.read(1)==b"","extra measurements")
    require((folder/"comparisons.csv").read_text()==table(data["reports"],data["hardware"]["values"]),
            "changed comparison table")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--work",type=Path)
    cli.add_argument("--archive",type=Path,default=study.ARCHIVE)
    cli.add_argument("--collect",type=int,metavar="CPU")
    args = cli.parse_args()
    if args.collect is not None:
        require(args.work,"provide timing inputs")
        export(args.work.resolve(),args.archive,args.collect)
    replay(args.archive)
