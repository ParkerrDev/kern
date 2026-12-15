"""Export and replay the two-slot map comparisons and user instruction counts."""
import argparse
from collections import defaultdict
from itertools import product
import csv
import gzip
import io
import json
import lzma
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace

from . import canonical, digest, images, map_pairs as study, map_scalar, map_spans, mask_replay
from . import private_replay, scan_checks, slot_counts
from .map_scalar_results import ranges
from . import scalar_slots, single_search
from ..contract import require
from ..observe import Capture
from ..observe.report import audit

BUILDS = (*study.COMPILERS,"Check")
NAMES = (*BUILDS,*study.PEERS)
# A separate proof checker briefly shared the timing CPU in the second
# parts schedule. Keep both original schedules and require a second pair.
GROUPS = study.GROUPS | {"repeat":(study.GROUPS["parts"][0],(20975533,22848031))}


def repeat(root,meta,cpu):
    path = root/"repeat"
    names,seeds = GROUPS["repeat"]
    for mode,name in product(images.MODES,names):
        folder = path/mode/("Kern" if name=="Slop" else name)
        folder.mkdir(parents=True)
        shutil.copy(root/mode/name/"program",folder/"program")
    aliases = {m+"/Kern":meta["programs"][m+"/Slop"] for m in images.MODES}
    inputs = dict(meta,programs=meta["programs"] | aliases)
    with map_spans.schedule(names):
        scalar_slots.collect(path,study.cases(),seeds,inputs,cpu,False)
        single_search.run(path,study.cases(),seeds,inputs,None)
    require(meta==study.describe(root),"changed repeat inputs")


def jobs():
    for (mode,label),case in study.cases().items():
        if mode=="process":
            yield "run/"+label,NAMES,case
    for mode in images.MODES:
        yield "build/"+mode,BUILDS,None


def count(root,folder,meta,meter,reader=slot_counts.measured):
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
                event,value = reader(folder,meter,cmd,case)
                events.add(event)
                values[key+"/"+name].append(value)
                if not case:
                    require(digest((folder/"out").read_bytes())==info["image"],"changed output")
    require(len(events)==1,"different events")
    return events.pop(),dict(values)


def normalized(root):
    # GNU as records the build directory. Compare a second digest that
    # drops debug records only. Never strip or replace a measured file.
    result = {}
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        out = Path(tmp)/"without-debug"
        for name in study.COMPILERS:
            subprocess.run(["objcopy","--strip-debug",root/name/"slop-cross",out],check=True,timeout=30)
            result[name] = digest(out.read_bytes())
    return result


def verify_build(root,folder):
    expected = json.loads((folder/"programs.json").read_bytes())
    meta = study.describe(root)
    check_inputs(meta)
    check_counts(expected["hardware"],expected["inputs"])
    require(meta["programs"]==expected["inputs"]["programs"],"changed program bytes")
    require(normalized(root)==expected["hardware"]["info"]["normalized"],"changed compiler outside debug data")
    print("Reproduced all task images and compiler images without debug records.")


def collect(root,meta,cpu):
    stamps = normalized(root)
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
            info = dict(cpu=cpu,event=event,normalized=stamps,inputs=digest(canonical(meta)),perf=digest(perf.read_bytes()),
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
            meta["compilers"]["Prior"]["sources"]==study.BASE and
            meta["compilers"]["Earlier"]["sources"]==map_scalar.BASE,"different compiler")
    require(meta["blocks"]==map_spans.BLOCKS,"different schedule")
    require(meta["modules"]["map_pairs.py"]==digest(Path(study.__file__).read_bytes()),"changed collector")
    previous = json.loads((map_scalar.ARCHIVE/"programs.json").read_bytes())["inputs"]
    require(set(meta["cases"])==set(previous["cases"])|set(study.EXTRA),"different case inventory")
    require(all(meta["cases"][k]==v for k,v in previous["cases"].items()),"changed baseline case")
    programs = meta["programs"]
    require(set(programs)=={m+"/"+n for m in images.MODES for n in (*NAMES,"batch")},"wrong program inventory")
    for mode in images.MODES:
        row = {n:programs[mode+"/"+n] for n in (*NAMES,"batch")}
        require(row["Slop"]==row["Check"],"different timing control")
        require(all(row[n]["source"]==row["Prior"]["source"] for n in BUILDS),"different task")
        for n in (*study.PEERS,"Prior","Earlier","batch"):
            old = {"Prior":"Slop","Earlier":"Prior"}.get(n,n)
            require(row[n]==previous["programs"][mode+"/"+old],"different reference")


def check_counts(data,meta):
    info,values = data["info"],data["values"]
    require(info["script"]==digest(Path(__file__).read_bytes()),"different analysis")
    require(info["inputs"]==digest(canonical(meta)),"different programs")
    stamps = info["normalized"]
    require(stamps.keys()==study.COMPILERS.keys() and len(set(stamps.values()))==len(stamps) and
            all(len(bytes.fromhex(v))==32 for v in stamps.values()),"bad compiler digest")
    require(info["cpu"]==data["host"]["cpu"] and
            info["samples"]==data["host"]["samples"]==digest(canonical(values)),"changed readings")
    require(set(values)=={k+"/"+n for k,names,_ in jobs() for n in names},"unexpected case")
    require(all(len(v)==slot_counts.ROUNDS and all(type(x) is int and x>0 for x in v) for v in values.values()),
            "invalid reading")


def decision(reports,key,peer):
    controls = [reports[g]["verdicts"][key+"Check"] for g in ("parts","repeat")]
    if controls!=["open","open"]:
        return "open"
    outcomes = {reports[g]["verdicts"][key+peer] for g,(names,_) in GROUPS.items() if peer in names[1:]}
    return outcomes.pop() if len(outcomes)==1 else "open"


def table(reports,values):
    out = io.StringIO()
    writer = csv.writer(out,lineterminator="\n")
    writer.writerow(["mode","case","group","peer","raw","identical","repeat_identical","time","ratio1","low1","high1",
                     "ratio2","low2","high2","min","max","peer_min","peer_max","instructions"])
    for mode,label in sorted(study.cases()):
        key = mode+"/"+label+"/"
        same = [reports[g]["verdicts"][key+"Check"] for g in ("parts","repeat")]
        for group,(names,_) in GROUPS.items():
            row = reports[group]
            for peer in names[1:]:
                raw = row["verdicts"][key+peer]
                result = decision(reports,key,peer)
                times = [f"{x[col]:.6f}" for x in row["measurements"][key+peer] for col in ("ratio","low","high")]
                hw = ranges(values,"run/"+label,peer) if mode=="process" else [""]*5
                writer.writerow([mode,label,group,peer,raw,*same,result,*times,*hw])
    return out.getvalue()


def export(root,folder,cpu):
    meta = study.describe(root)
    check_inputs(meta)
    repeat(root,meta,cpu)
    hardware = collect(root,meta,cpu)
    check_counts(hardware,meta)
    require(meta==study.describe(root),"changed inputs during capture")
    folder.mkdir(parents=True)
    reports = {}
    aliases = {m+"/Kern":meta["programs"][m+"/Slop"] for m in images.MODES}
    with lzma.open(folder/"samples.xz","xb",preset=2) as stream:
        for group,(_,seeds) in GROUPS.items():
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
    require(data["reports"].keys()==GROUPS.keys(),"different groups")
    with lzma.open(folder/"samples.xz","rb") as stream:
        for group,(names,seeds) in GROUPS.items():
            report = data["reports"][group]
            require(set(report["host"])==set(map(str,seeds)) and
                    [o["seed"] for o in report["observations"]]==list(seeds),"different schedules")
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
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--collect",type=int,metavar="CPU")
    mode.add_argument("--verify-build",type=Path,metavar="WORK")
    args = cli.parse_args()
    if args.collect is not None:
        require(args.work,"provide timing inputs")
        export(args.work.resolve(),args.archive,args.collect)
    if args.verify_build is not None:
        verify_build(args.verify_build.resolve(),args.archive)
    else:
        replay(args.archive)
