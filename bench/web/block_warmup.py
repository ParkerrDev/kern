"""Hold measured order and binaries fixed while varying only the first workload in Node."""
import argparse
import json
import os
from math import isfinite
from statistics import median
import sys

from bench import measure
from build import SRC
from counter_memory import identity
from count import encoded
import block_runs as runs
import scan_report as r

HERE = runs.probes.HERE/"warmup"
NAMES = ("Slop","Prior","Copy","PriorCopy")
MODES = ("block","middle","even","double","wide")
BYTES = dict(zip(MODES,("128","128 to 255","256","256 to 383","384 to 511"),strict=True))
FIRST = ("block","double")
# Each order has two adjacent pairs. Reverse treatment order in the second pair.
PAIRS = (("normal",FIRST),("reversed",FIRST[::-1]),("reversed",FIRST),("normal",FIRST[::-1]))


def sources():
    return {**runs.sources(),"block_warmup.py":identity((SRC/"block_warmup.py").read_bytes())}


def specs(build):
    return {name:build["modules"]["Prior" if name=="PriorCopy" else name] for name in NAMES}


def drivers(build):
    files = {}
    for name,spec in specs(build).items():
        label = "Prior" if name=="PriorCopy" else name
        raw = (runs.HERE/(label+".driver.wasm")).read_bytes()
        if identity(raw)!=spec["driver"]:
            raise ValueError("Changed warmup driver")
        files[name] = encoded(raw)
    return files


def payload(files,side,first):
    # The common harness reverses the modes in its second schedule.
    # Insert the conditioning workload so it always runs first.
    reverse = side=="reversed"
    order = [*MODES, "intro"] if reverse else ["intro", *MODES]
    modes = {key:runs.MODES[first if key=="intro" else key] for key in order}
    return dict(files=dict(reversed(files.items())) if reverse else files,
                modes=modes,rows=r.p.ROWS,rounds=runs.ROUNDS,reverse=reverse)


def study(cpu,build):
    sys.path.insert(0,str(SRC.resolve().parents[1]))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    HERE.mkdir(parents=True,exist_ok=True)
    files = drivers(build)
    log = HERE/"host.json"
    available = os.sched_getaffinity(0)
    trials = []
    try:
        with Capture(log,exclude=[cpu]) as session:
            os.sched_setaffinity(0,[cpu])
            for side,order in PAIRS:
                for first in order:
                    with session.trial("web","warmup order",len(trials)):
                        request = payload(files,side,first)
                        data = measure("node",request,"scan_rows.js")
                    trials.append(dict(side=side,first=first,widths=request["modes"],data=data))
                    print(len(trials),side,first,"checked",data["checks"],flush=True)
    finally:
        os.sched_setaffinity(0,available)
    host = audit(log)
    conditions = {k:host[k] for k in ("samples","risks","gaps","review","acceptance")}
    record = dict(affinity=[cpu],conditions=conditions,modules=specs(build),sources=sources(),
                  modes={m:runs.MODES[m] for m in MODES},trials=trials)
    (HERE/"runs.json").write_text(json.dumps(record,separators=(",",":"))+"\n")


def validate(record,build,node):
    if (record["modules"]!=specs(build) or record["sources"]!=sources()
            or record["modes"]!={m:list(runs.MODES[m]) for m in MODES}):
        raise ValueError("Changed warmup comparison")
    host = record["conditions"]
    if (len(record["affinity"])!=1 or host["acceptance"]!="NOT_RUN" or host["samples"]<2
            or not isinstance(host["risks"],list) or not isinstance(host["gaps"],list)):
        raise ValueError("Missing warmup observations")
    schedule = [(side,first) for side,order in PAIRS for first in order]
    seen = []
    for trial,(side,first) in zip(record["trials"],schedule,strict=True):
        data = trial["data"]
        if (trial["side"],trial["first"])!=(side,first) or data["version"]!=node:
            raise ValueError("Changed warmup version or order")
        request = payload(dict.fromkeys(NAMES),side,first)
        if trial["widths"]!={m:list(value) for m,value in request["modes"].items()}:
            raise ValueError("Changed warmup schedule")
        step = -1 if side=="reversed" else 1
        labels = list(NAMES[::step])
        modes = ["intro",*MODES[::step]]
        if (data["creation"]!=labels or list(data["results"])!=modes or data["rows"]!=r.p.ROWS
                or data["checks"]!=(runs.ROUNDS+3)*r.p.ROWS*len(modes)*len(NAMES) or data in seen):
            raise ValueError("Missing, duplicated or reordered warmup process")
        seen.append(data)
        for group in data["results"].values():
            samples = group["samples"]
            if ((group["salts"],group["order"])!=r.schedule(labels,runs.ROUNDS) or list(samples)!=labels
                    or any(len(v)!=runs.ROUNDS or any(type(t) not in (int,float) or not isfinite(t) or t<=0
                           for t in v) for v in samples.values())):
                raise ValueError("Changed warmup samples")


def med(trial,mode,name):
    return median(trial["data"]["results"][mode]["samples"][name])


def table(record):
    rows = []
    for mode in MODES:
        for name in ("Slop","Prior"):
            times = []
            for first in FIRST:
                trials = [t for t in record["trials"] if t["first"]==first]
                times.append(median(med(t,mode,name) for t in trials))
            gaps = []
            for trial in record["trials"]:
                other = "Copy" if name=="Slop" else "PriorCopy"
                gaps.append(abs(med(trial,mode,name)-med(trial,mode,other)))
            lower = 0
            for k in range(0,len(record["trials"]),2):
                pair = {t["first"]:med(t,mode,name) for t in record["trials"][k:k+2]}
                lower += pair["block"]<pair["double"]
            rows.append([BYTES[mode],name,*(f"{t:.3f}" for t in times),lower,f"{max(gaps):.3f}"])
    return r.table(["Bytes","Build","128 first","256 to 383 first",
                    "128 first faster in pairs","Largest copy gap"],rows)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int,required=True)
    args = cli.parse_args()
    if args.cpu not in os.sched_getaffinity(0):
        cli.error("Supply an available CPU")
    build = r.read(runs.HERE/"builds.json")
    runs.study().controls(build)
    study(args.cpu,build)
    record = r.read(HERE/"runs.json")
    validate(record,build,build["versions"]["node"])
    print(table(record))
