"""Archive handle-free samples and replay the map writer comparison offline."""
import argparse
from contextlib import contextmanager
import csv
import gzip
import io
import json
import lzma
from pathlib import Path
from types import SimpleNamespace

from . import bounded_replay, canonical, digest, images, map_resources as memory, map_writer as study
from . import private_replay, scan_checks, stride_counts, two_fields
from .map_scalar_results import ranges
from ..contract import require
from ..observe import write_report
from ..observe.report import audit


@contextmanager
def counters():
    # Reuse the exact meter from the strided-reader study. Only the
    # case inventory and mapping from program name to compiler change.
    previous = stride_counts.study
    try:
        stride_counts.study = study
        yield stride_counts
    finally:
        stride_counts.study = previous


def sample(root,seed,meta):
    path = root/str(seed)
    host = audit(path/"host.json")
    raw = gzip.decompress((path/"samples.gz").read_bytes())
    cpu = host["metadata"]["cpu"]
    require(host["metadata"]==dict(inputs=meta,seed=seed,cpu=cpu,samples=digest(raw)),"input drift")
    require(host["observer"]["target_cpus"]==[cpu] and host["window"]["completed"] and
            len(host["trials"])==1 and host["trials"][0]["completed"],"incomplete capture")
    require(len(raw)<private_replay.PROGRAM_LIMIT and b"\n" not in raw,"invalid sample length")
    return raw


def summarize(root,group,meta):
    names,seeds = study.GROUPS[group]
    spec = study.inputs(meta,names[0])
    observations,runs = [],[]
    with study.schedule(names):
        for seed in seeds:
            raw = sample(root,seed,spec)
            host = scan_checks.conditions(root/str(seed)/"host.json")
            observations.append(dict(seed=seed,**host))
            pairs = two_fields.pairs(json.loads(raw),study.cases(),seed)
            runs.append(bounded_replay.estimate(pairs,seed))
    cells = {k:[r[k] for r in runs] for k in runs[0]}
    return dict(observations=observations,measurements=cells,
                verdicts={k:two_fields.verdict(v) for k,v in cells.items()})


def verify_inputs(meta):
    study.check_programs(meta["programs"])
    compilers = meta["compilers"]
    require(compilers.keys()==set(study.TOOLS) and compilers["Slop"]["sources"]==study.TARGET and
            compilers["Prior"]["sources"]==study.BASE,"wrong compiler inventory")
    require(meta["blocks"]==study.BLOCKS and
            meta["modules"]["map_writer.py"]==digest(Path(study.__file__).read_bytes()) and
            meta["modules"]["bounded_replay.py"]==digest(Path(bounded_replay.__file__).read_bytes()),
            "changed collector or replay")
    require(meta["cases"]=={k:[digest(v.packet),digest(a)] for (_,k),(v,a) in study.cases().items()},
            "changed input or output")


def validate(data):
    meta = data["inputs"]
    verify_inputs(meta)
    require(digest(canonical(meta))==data["inputs_sha256"] and
            data["analysis"]==digest(Path(__file__).read_bytes()),"different inputs or analysis")
    with counters() as meter:
        for kind in ("memory","instructions"):
            meter.validate(data[kind],meta,kind)
    require(data["reports"].keys()==study.GROUPS.keys(),"unexpected comparison group")
    for group,(names,seeds) in study.GROUPS.items():
        report = data["reports"][group]
        cells = report["measurements"]
        require([obs["seed"] for obs in report["observations"]]==list(seeds) and
                cells.keys()=={f"{m}/{k}/{n}" for m,k in study.cases() for n in names[1:]} and
                all(len(v)==len(seeds) for v in cells.values()),"wrong schedules")
        require(report["verdicts"]=={k:two_fields.verdict(v) for k,v in cells.items()},"wrong verdicts")


def aliases(values,key,caller):
    # The historical range checkers refer to the tested pair as Slop and Check.
    if caller=="Slop":
        return values
    return {key+n:values[key+{"Slop":caller,"Check":study.CALLERS[caller][1]}.get(n,n)]
            for n in study.NAMES}


def table(data):
    reports = data["reports"]
    limits = memory.bounds(data["memory"]["controls"])
    out = io.StringIO()
    writer = csv.writer(out,lineterminator="\n")
    writer.writerow(["mode","case","caller","group","peer","raw","copy1","copy2","time",
                     "ratio1","low1","high1","ratio2","low2","high2","min","max","peer_min","peer_max",
                     "instructions","peak_kib","minor_faults"])
    for mode,label in sorted(study.cases()):
        key = mode+"/"+label+"/"
        count = "run/"+label
        for group,(names,_) in study.GROUPS.items():
            caller = names[0]
            copy = study.CALLERS[caller][1]
            checks = [reports[g]["verdicts"][key+copy] for g,(ns,_) in study.GROUPS.items() if ns[0]==caller]
            report = reports[group]
            for name in names[1:]:
                raw = report["verdicts"][key+name]
                verdict = raw if checks==["open","open"] else "open"
                times = [f"{r[k]:.6f}" for r in report["measurements"][key+name] for k in ("ratio","low","high")]
                hw = [""]*7
                if mode=="process":
                    counts,resources = (aliases(data[kind]["values"],count+"/",caller)
                                        for kind in ("instructions","memory"))
                    hw = [*ranges(counts,count,name),
                          *(memory.direction(resources,count,name,i,limits) for i in (0,1))]
                writer.writerow([mode,label,caller,group,name,raw,*checks,verdict,*times,*hw])
    return out.getvalue()


def export(root,folder,cpu):
    require(not folder.exists(),"choose a new archive")
    meta = study.describe(root)
    verify_inputs(meta)
    data = dict(inputs=meta,inputs_sha256=digest(canonical(meta)),analysis=digest(Path(__file__).read_bytes()),
                reports={})
    folder.mkdir(parents=True)
    with counters() as meter:
        for kind in ("instructions","memory"):
            data[kind] = meter.collect(root,meta,kind,cpu)
            meter.validate(data[kind],meta,kind)
            require(study.describe(root)==meta,"input drift during meter pass")
            print(kind,"collected",flush=True)
    with lzma.open(folder/"samples.xz","xb",preset=2) as stream:
        for group,(names,seeds) in study.GROUPS.items():
            path = root/group
            cached = path/"summary.json"
            report = json.loads(cached.read_bytes()) if cached.exists() else summarize(path,group,meta)
            for seed,obs in zip(seeds,report["observations"],strict=True):
                require(obs==dict(seed=seed,**scan_checks.conditions(path/str(seed)/"host.json")),
                        "changed host observation")
                stream.write(sample(path,seed,study.inputs(meta,names[0]))+b"\n")
            data["reports"][group] = report
    data["sha256"] = digest((folder/"samples.xz").read_bytes())
    validate(data)
    write_report(folder/"programs.json",data)
    (folder/"comparisons.csv").write_text(table(data))


def replay(folder,work=None):
    data = json.loads((folder/"programs.json").read_bytes())
    validate(data)
    require(data["sha256"]==digest((folder/"samples.xz").read_bytes()),"changed samples")
    require(table(data)==(folder/"comparisons.csv").read_text(),"changed comparisons")
    if work is not None:
        fresh = study.describe(work)
        old = data["inputs"]
        require(fresh["programs"]==old["programs"] and
                all(fresh["compilers"][n]["normalized"]==old["compilers"][n]["normalized"] for n in study.TOOLS),
                "different programs or compiler outside debug records")
        print("All task programs and compiler images without debug records match.")
        return
    with lzma.open(folder/"samples.xz","rb") as stream:
        for group,(names,seeds) in study.GROUPS.items():
            report = dict(data["reports"][group],inputs=data["inputs"])
            with study.schedule(names):
                bounded_replay.replay(stream,report,SimpleNamespace(SEEDS=seeds,programs=study.cases))
            print(group,"replayed",flush=True)
        require(stream.read(1)==b"","extra samples")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--work",type=Path)
    cli.add_argument("--archive",type=Path,default=study.ARCHIVE)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--collect",type=int,metavar="CPU")
    mode.add_argument("--verify-build",type=Path,metavar="WORK")
    args = cli.parse_args()
    if args.collect is not None:
        require(args.work,"provide the timing directory")
        export(args.work.resolve(),args.archive,args.collect)
    replay(args.archive,args.verify_build)
