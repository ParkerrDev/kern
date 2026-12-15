"""Audit the map timing captures and compare retired user instructions."""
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

from . import canonical, digest, images, map_spans as study, mask_replay, private_replay
from . import map_reader, scan_checks, slot_counts
from .map_path_results import lower
from ..contract import require
from ..observe import Capture
from ..observe.report import audit

NAMES = tuple(dict.fromkeys(n for group,_ in map_reader.GROUPS.values() for n in group))
CONTROLS = {"Batch":("batch","Copy"),"Single":("scalar","Twin"),
            "Reader":("reader","Check"),"Scalar":("original-peers","OriginalCopy")}
ITERATIONS = slot_counts.ROUNDS


def jobs():
    for (mode,label),case in study.cases().items():
        if mode=="process":
            yield "run/"+label,NAMES,case
    for mode in images.MODES:
        for names in (("Batch","Bulk","Copy"),("Single","Scalar","Twin"),("Reader","Check","OriginalCopy")):
            yield "build/"+mode,names,None


def count(root,folder,meta,perf):
    events = set()
    readings = defaultdict(list)
    for key,names,case in jobs():
        mode = "process" if case else key.split("/")[1]
        for i in range(ITERATIONS):
            for n in (names if i%2==0 else names[::-1]):
                program = map_reader.binary(root,mode,n)
                info = meta["programs"][mode+"/"+n]
                if case:
                    shutil.copy(program,folder/"program")
                    require(digest((folder/"program").read_bytes())==info["image"],"changed process")
                    cmd = ["./program",case[0].operation]
                else:
                    src = program.with_name("kernels.kn")
                    require(digest(src.read_bytes())==info["source"],"changed compiler input")
                    shutil.copyfile(src,folder/"task.kn")
                    tool = root/"Batch"
                    if n in ("Bulk","Scalar"):
                        tool = root/"original/Bulk"
                    if n in ("Reader","Check","OriginalCopy"):
                        tool = root/"Reader"
                    shutil.copy(tool/"slop-cross",folder/"compiler")
                    (folder/"out").unlink(missing_ok=True)
                    cmd = ["./compiler","build","task.kn",*images.KERN,"-o","out"]
                event,value = slot_counts.measured(folder,perf,cmd,case)
                events.add(event)
                readings[key+"/"+n].append(value)
                if not case:
                    require(digest((folder/"out").read_bytes())==info["image"],"different build output")
    require(len(events)==1,"changed counter")
    return events.pop(),dict(readings)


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
    require(raw["metadata"]==info and raw["observer"]["target_cpus"]==[cpu]
            and raw["window"]["completed"] and len(raw["trials"])==1 and raw["trials"][0]["completed"],
            "incomplete counter capture")
    return dict(info=info,host=scan_checks.conditions(host),values=values)


def check_inputs(meta):
    require(meta["study"]==digest(Path(study.__file__).read_bytes()),"study drift")
    require(meta["versions"]["Batch"][0]==study.TARGET and meta["blocks"]==study.BLOCKS,"different runtime or plan")
    require(meta["versions"]["Reader"][0]==map_reader.TARGET and
            meta["follow"]==digest(Path(map_reader.__file__).read_bytes()),"different follow-up")
    programs = meta["programs"]
    expected = {mode+"/"+n for mode in images.MODES for n in NAMES}
    require(set(programs)==expected,"unexpected program inventory")
    earlier = json.loads((study.map_paths.ARCHIVE/"programs.json").read_bytes())["inputs"]
    for mode in images.MODES:
        data = {name:programs[mode+"/"+name] for name in NAMES}
        for name in ("Bulk","Combined","Scalar","Clang","GCC","Rust"):
            ref = mode+"/"+study.ALIAS.get(name,name)
            require(data[name]==earlier["programs"][ref],"different comparison executable")
        for name,(_,duplicate) in CONTROLS.items():
            require(data[name]==data[duplicate],"different duplicate executable")
        for name in ("Reader","Batch","Vector"):
            require(data[name]["source"]==data["Bulk"]["source"],"different batch source")
        require(data["Single"]["source"]==data["Scalar"]["source"],"different scalar source")


def check_counts(data,meta):
    info,values = data["info"],data["values"]
    require(info["script"]==digest(Path(__file__).read_bytes()),"different analysis")
    require(info["inputs"]==digest(canonical(meta)),"different programs")
    require(info["cpu"]==data["host"]["cpu"] and
            info["samples"]==data["host"]["samples"]==digest(canonical(values)),"changed readings")
    require(set(values)=={k+"/"+n for k,names,_ in jobs() for n in names},"unexpected case")
    require(all(len(v)==ITERATIONS and all(type(x) is int and x>0 for x in v) for v in values.values()),
            "invalid reading")


def ranges(values,key,name,other):
    a,b,twin = (values[key+"/"+n] for n in (name,other,CONTROLS[name][1]))
    verdict = lower(a,b) if lower(a,twin)=="open" else "open"
    return min(a),max(a),min(b),max(b),verdict


def table(reports,values):
    out = io.StringIO()
    writer = csv.writer(out,lineterminator="\n")
    writer.writerow(["mode","case","program","peer","raw","identical","time","ratio1","low1","high1",
                     "ratio2","low2","high2","min","max","peer_min","peer_max","instructions"])
    for mode,k in sorted(study.cases()):
        key = mode+"/"+k+"/"
        for group,(names,_) in map_reader.GROUPS.items():
            name = names[0]
            source,twin = CONTROLS[name]
            same = reports[source]["verdicts"][key+twin]
            for peer in names[1:]:
                row = reports[group]
                raw = row["verdicts"][key+peer]
                result = raw if same=="open" else "open"
                times = [f"{x[col]:.6f}" for x in row["measurements"][key+peer] for col in ("ratio","low","high")]
                hw = ranges(values,"run/"+k,name,peer) if mode=="process" else [""]*5
                writer.writerow([mode,k,name,peer,raw,same,result,*times,*hw])
    return out.getvalue()


def export(root,folder,cpu):
    initial = study.describe(root)
    meta = map_reader.describe(root,initial)
    check_inputs(meta)
    hardware = collect(root,meta,cpu)
    check_counts(hardware,meta)
    require(meta==map_reader.describe(root,study.describe(root)),"changed inputs during capture")
    folder.mkdir(parents=True)
    reports = {}
    with lzma.open(folder/"samples.xz","xb",preset=2) as stream:
        for group,(names,seeds) in map_reader.GROUPS.items():
            path = root/group
            row = json.loads((path/"results.json").read_bytes())
            inputs = meta if group in map_reader.FOLLOW else initial
            require(row.pop("inputs")==map_reader.spec(inputs,names),"changed timing builds")
            row["host"] = {}
            for seed in seeds:
                run = path/str(seed)
                row["host"][str(seed)] = scan_checks.conditions(run/"host.json")
                raw = gzip.decompress((run/"samples.gz").read_bytes())
                require(len(raw)<private_replay.PROGRAM_LIMIT and b"\n" not in raw,"invalid archive")
                stream.write(raw+b"\n")
            reports[group] = row
    data = dict(inputs=meta,reports=reports,hardware=hardware,
                writer=digest((study.ARCHIVE/"writer.patch").read_bytes()),
                sha256=digest((folder/"samples.xz").read_bytes()))
    (folder/"programs.json").write_text(json.dumps(data,sort_keys=True,indent=2)+"\n")
    (folder/"comparisons.csv").write_text(table(reports,hardware["values"]))


def replay(folder):
    data = json.loads((folder/"programs.json").read_bytes())
    meta = data["inputs"]
    check_inputs(meta)
    require(data["writer"]==digest((study.ARCHIVE/"writer.patch").read_bytes()),"changed writer patch")
    require(data["reports"].keys()==map_reader.GROUPS.keys(),"different groups")
    check_counts(data["hardware"],meta)
    require(data["sha256"]==digest((folder/"samples.xz").read_bytes()),"changed archive")
    with lzma.open(folder/"samples.xz","rb") as stream:
        for group,(names,seeds) in map_reader.GROUPS.items():
            report = data["reports"][group]
            require(set(report["host"])==set(map(str,seeds)),"different schedules")
            for obs in report["observations"]:
                host = report["host"][str(obs["seed"])]
                require(all(host[k]==v for k,v in obs.items() if k!="seed"),"changed observation")
            with study.schedule(names):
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
        require(args.work,"provide the timing folder")
        export(args.work.resolve(),args.archive,args.collect)
    replay(args.archive)
