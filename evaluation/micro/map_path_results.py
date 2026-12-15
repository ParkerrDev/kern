"""Check both timing schedules and whole-process instruction counts for batched maps."""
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

from . import canonical, digest, map_paths as study, mask_replay, private_replay
from . import scan_checks, slot_counts
from ..contract import require
from ..observe import Capture
from ..observe.report import audit

NAMES = tuple(dict.fromkeys(n for names,_ in study.GROUPS.values() for n in names))


def instruction_counts(work,meta,cpu):
    dest = work/"retired"
    dest.mkdir()
    perf = Path(shutil.which("perf"))
    host = dest/"host.json"
    counters = set()
    counts = defaultdict(list)
    saved = os.sched_getaffinity(0)
    require(cpu in saved,"requested CPU unavailable")
    try:
        with Capture(host,exclude=[cpu]) as record:
            os.sched_setaffinity(0,{cpu})
            with record.trial("user","instructions",0):
                for (mode,k),payload in study.cases().items():
                    if mode!="process":
                        continue
                    for i in range(slot_counts.ROUNDS):
                        for name in (NAMES if i%2==0 else NAMES[::-1]):
                            path = dest/"program"
                            shutil.copy(work/mode/name/"program",path)
                            require(digest(path.read_bytes())==meta["programs"][mode+"/"+name]["image"],
                                    "changed counted binary")
                            cmd = ["./program",payload[0].operation]
                            event,count = slot_counts.measured(dest,perf,cmd,payload)
                            counters.add(event)
                            counts[k+"/"+name].append(count)
            require(len(counters)==1,"counter changed")
            info = dict(cpu=cpu,event=counters.pop(),inputs=digest(canonical(meta)),
                        perf=digest(perf.read_bytes()),samples=digest(canonical(counts)),
                        script=digest(Path(__file__).read_bytes()))
            record.metadata.update(info)
    finally:
        os.sched_setaffinity(0,saved)
    raw = audit(host)
    require(raw["metadata"]==info and raw["observer"]["target_cpus"]==[cpu]
            and raw["window"]["completed"] and len(raw["trials"])==1 and raw["trials"][0]["completed"],
            "incomplete counter capture")
    return dict(info=info,host=scan_checks.conditions(host),values=counts)


def check_counts(data,meta):
    counts,info = data["values"],data["info"]
    require(info["script"]==digest(Path(__file__).read_bytes()),"count script drift")
    require(info["inputs"]==digest(canonical(meta)),"unmatched programs")
    require(info["cpu"]==data["host"]["cpu"] and
            info["samples"]==data["host"]["samples"]==digest(canonical(counts)),"changed hardware data")
    require(set(counts)=={k+"/"+n for _,k in study.cases() for n in NAMES},"wrong cases")
    for values in counts.values():
        require(len(values)==slot_counts.ROUNDS and all(type(x) is int and x>0 for x in values),
                "bad counter observation")


def lower(a,b):
    if max(a)<min(b):
        return "lower"
    return "higher" if min(a)>max(b) else "open"


def table(reports,counts):
    out = io.StringIO()
    writer = csv.writer(out,lineterminator="\n")
    writer.writerow(["mode","case","peer","raw","identical","time","ratio1","low1","high1",
                     "ratio2","low2","high2","min","max","peer_min","peer_max","instructions"])
    for mode,k in sorted(study.cases()):
        key = mode+"/"+k+"/"
        same = reports["changes"]["verdicts"][key+"Same"]
        for group,(names,_) in study.GROUPS.items():
            for peer in names[1:]:
                row = reports[group]
                raw = row["verdicts"][key+peer]
                result = raw if same=="open" else "open"
                stats = [f"{x[col]:.6f}" for x in row["measurements"][key+peer] for col in ("ratio","low","high")]
                hw = [""]*5
                if mode=="process":
                    a,b = counts[k+"/Kern"],counts[k+"/"+peer]
                    control = lower(a,counts[k+"/Same"])
                    hw = [min(a),max(a),min(b),max(b),lower(a,b) if control=="open" else "open"]
                writer.writerow([mode,k,peer,raw,same,result,*stats,*hw])
    return out.getvalue()


def export(work,dest,cpu):
    meta = study.describe(work)
    hw = instruction_counts(work,meta,cpu)
    require(meta==study.describe(work),"changed programs during capture")
    dest.mkdir(parents=True)
    reports = {}
    with lzma.open(dest/"samples.xz","xb",preset=2) as stream:
        for group,(_,seeds) in study.GROUPS.items():
            folder = work/group
            row = json.loads((folder/"results.json").read_bytes())
            require(row.pop("inputs")==meta,"mismatched timing programs")
            row["host"] = {}
            for seed in seeds:
                run = folder/str(seed)
                row["host"][str(seed)] = scan_checks.conditions(run/"host.json")
                raw = gzip.decompress((run/"samples.gz").read_bytes())
                require(len(raw)<private_replay.PROGRAM_LIMIT and b"\n" not in raw,"invalid sample")
                stream.write(raw+b"\n")
            reports[group] = row
    manifest = dict(inputs=meta,reports=reports,hardware=hw,sha256=digest((dest/"samples.xz").read_bytes()))
    (dest/"programs.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
    (dest/"comparisons.csv").write_text(table(reports,hw["values"]))


def replay(folder):
    data = json.loads((folder/"programs.json").read_bytes())
    meta = data["inputs"]
    require(meta["study"]==digest(Path(study.__file__).read_bytes()),"changed timing script")
    for p in ("rows","pairs"):
        require(meta["changes"][p]==digest((study.ARCHIVE/(p+".patch")).read_bytes()),"changed experiment")
    check_counts(data["hardware"],meta)
    require(digest((folder/"samples.xz").read_bytes())==data["sha256"],"changed sample archive")
    with lzma.open(folder/"samples.xz","rb") as stream:
        for group,(names,seeds) in study.GROUPS.items():
            report = data["reports"][group]
            for obs in report["observations"]:
                host = report["host"][str(obs["seed"])]
                require(all(host[k]==v for k,v in obs.items() if k!="seed"),"changed host summary")
            spec = SimpleNamespace(SEEDS=seeds,programs=study.cases)
            with study.group_names(names):
                mask_replay.program_replay(stream,dict(report,inputs=meta),spec)
        require(stream.read(1)==b"","extra timing records")
    require((folder/"comparisons.csv").read_text()==table(data["reports"],data["hardware"]["values"]),
            "changed comparison table")
    print("Batched query timings and hardware counts replayed")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--work",type=Path)
    cli.add_argument("--archive",type=Path,default=study.ARCHIVE)
    cli.add_argument("--collect",type=int,metavar="CPU")
    args = cli.parse_args()
    if args.collect is not None:
        require(args.work,"supply the folder of timed programs")
        export(args.work.resolve(),args.archive,args.collect)
    replay(args.archive)
