"""Replay paired timings and count ranges for the shared x86-64 checksum."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import median

from . import generate, oracle, scan_checks
from . import canonical, checksum as study, digest, summary
from ..contract import require
from ..stats.timings import ratios


def validate(data):
    info,inputs = data["metadata"],data["inputs"]
    collector = Path(study.__file__).read_bytes()
    # The recorded file had one additional blank line at EOF.
    if info["collector"]=="b7cd6a00626c7cfacdcf280c5668ff2ba7eb5dfee7816c89f51761319ffa98d5":
        collector += b"\n"
    require(info["inputs"]==digest(canonical(inputs)) and
            info["collector"]==digest(collector),"collector or input drift")
    tools = inputs["tools"]
    require(set(tools)==set(study.NAMES) and tools["Slop"]==tools["Copy"] and
            tools["Slop"]["normalized"]!=tools["Prior"]["normalized"],"wrong compilers")
    keys = set()
    for case,src,flags,arg,packet,answer in study.cases():
        row = inputs["cases"][case]
        require(row["flags"]==flags and row["arg"]==arg and row["source"]==summary(src) and
                row["input"]==summary(packet) and row["output"]==summary(answer),"different workload")
        p = row["programs"]
        a,b = row["span"]
        require(set(p)==set(study.NAMES) and p["Slop"]==p["Copy"] and p["Slop"]!=p["Prior"] and
                p["Slop"]["bytes"]==p["Prior"]["bytes"] and 0<=a<=b<p["Prior"]["bytes"]-4 and
                b-a<48,"invalid executable comparison")
        keys.update(("build/"+case,"run/"+case))
    require(len(keys)==2*len(inputs["cases"])==14,"wrong cases")
    require([run["seed"] for run in data["runs"]]==[*study.SEEDS,0],"wrong schedules")
    for run in data["runs"]:
        host = run["host"]
        require(host["samples"]==digest(canonical(run["rows"])) and host["cpu"]==info["cpu"],
                "changed measurements")
    return sorted(keys)


def schedule(keys, run):
    pairs = defaultdict(list)
    for raw,(block,k,order) in zip(run["rows"],study.plan(keys,run["seed"]),strict=True):
        i,key,items = raw
        require((i,key)==(block,k) and tuple(n for n,_ in items)==order and
                all(type(v) is int and v>0 for _,v in items),"wrong time or order")
        if block<0:
            continue
        times = dict(items)
        for peer in ("Prior","Copy"):
            first = "candidate" if order.index("Slop")<order.index(peer) else "baseline"
            pairs[k+"/"+peer].append(dict(block=str(i),candidate=times["Slop"],baseline=times[peer],
                                          candidate_ok=True,baseline_ok=True,first=first))
    cells = ratios(pairs,sorted(pairs),False)["cells"]
    for key,rows in pairs.items():
        cells[key]["order"] = [median(x["candidate"]/x["baseline"] for x in rows if x["first"]==first)
                               for first in ("candidate","baseline")]
    return cells


def direction(estimates):
    if all(max(*x["simultaneous95"],*x["order"])<1 for x in estimates):
        return "lower"
    if all(min(*x["simultaneous95"],*x["order"])>1 for x in estimates):
        return "higher"
    return "open"


def counters(keys, run):
    out,events = {},set()
    rows = iter(run["rows"])
    for key in keys:
        readings = defaultdict(list)
        for i in range(4):
            block,k,values = next(rows)
            order = study.NAMES if i%2==0 else study.NAMES[::-1]
            require((block,k)==(i,key) and tuple(v[0] for v in values)==order,"wrong counter order")
            for name,event,value in values:
                require(type(value) is int and value>0 and ("instructions/u" in event or event=="instructions:u"),
                        "invalid counter")
                events.add(event)
                readings[name].append(value)
        spans = {name:[min(v),max(v)] for name,v in readings.items()}
        a,b,c = (spans[n] for n in study.NAMES)
        verdict = "open"
        if max(a[0],c[0])<=min(a[1],c[1]):
            if max(a[1],c[1])<b[0]:
                verdict = "lower"
            if min(a[0],c[0])>b[1]:
                verdict = "higher"
        out[key] = dict(spans=spans,instructions=verdict)
    require(next(rows,None) is None and len(events)==1,"extra rows or mixed events")
    return out


def replay(data):
    keys = validate(data)
    results = counters(keys,data["runs"][-1])
    trials = [schedule(keys,run) for run in data["runs"][:-1]]
    for k,v in results.items():
        v["timings"] = [r[k+"/Prior"] for r in trials]
        v["copies"] = [r[k+"/Copy"] for r in trials]
        v["time"] = direction(v["timings"]) if direction(v["copies"])=="open" else "open"
    return results


def table(results):
    lines = ["| Job | Prior instructions | Slop instructions | Copy instructions | First time ratio | Second time ratio | Time |",
             "| --- | ---: | ---: | ---: | ---: | ---: | --- |"]
    for k,v in results.items():
        def span(name):
            lo,hi = v["spans"][name]
            return f"{lo:,}" if lo==hi else f"{lo:,} to {hi:,}"
        def timing(x):
            lo,hi = x["simultaneous95"]
            return f"{x['ratio']:.3f} [{lo:.3f}, {hi:.3f}]"
        row = [k,span("Prior"),span("Slop"),span("Copy"),*map(timing,v["timings"]),v["time"]]
        lines.append("| "+" | ".join(row)+" |")
    return "\n".join(lines)


def trace(work):
    # Both full-size task programs execute the same startup code for
    # an empty map request. Keep single-step trace files small.
    case = generate.vector("empty","hash_map_lookup",b"")
    reply = oracle.answer(case.operation,case.packet)
    for name in ("scalar","batch"):
        path = work/name
        counts = {}
        for version in ("Slop","Prior"):
            image = path/("run"+version)
            code = image.read_bytes()
            entry = int.from_bytes(code[24:32],"little")
            log = path/("trace-"+version)
            steps = scan_checks.executed("qemu-x86_64-static",image,case,reply,log)
            counts[version] = sum(n for offset,n in steps.items() if offset>=entry)
        words,tail = divmod(len(code)-4,8)
        require(counts["Prior"]-counts["Slop"]==words+2*tail-2,"unexpected startup delta")
        print(name,"startup instructions",counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report",type=Path,default=study.REPORT)
    parser.add_argument("--work",type=Path)
    parser.add_argument("--prior",type=Path)
    parser.add_argument("--candidate",type=Path)
    parser.add_argument("--collect",type=int,metavar="CPU")
    args = parser.parse_args()
    if args.work:
        require(args.prior and args.candidate,"supply both compiler paths")
        paths = args.work.resolve(),args.prior.resolve(),args.candidate.resolve()
        if args.collect is not None:
            study.collect(*paths,args.collect)
            args.report = args.work/"measurements.json"
        else:
            _,fresh = study.prepare(*paths)
            old = json.loads(args.report.read_bytes())["inputs"]
            require(fresh["cases"]==old["cases"] and all(fresh["tools"][n]["normalized"]==
                    old["tools"][n]["normalized"] for n in study.NAMES),"rebuild differs")
            trace(args.work.resolve())
            print("Compiler images without debug and complete task programs matched.")
    else:
        require(args.collect is None and not args.prior and not args.candidate,"supply --work")
    print(table(replay(json.loads(args.report.read_bytes()))))


if __name__=="__main__":
    main()
