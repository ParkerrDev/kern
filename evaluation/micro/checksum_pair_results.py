"""Validate paired checksum measurements, count intervals and startup traces."""
import argparse
import json
from pathlib import Path

from . import canonical, checksum, checksum_pairs as study, checksum_results as analysis
from . import digest, generate, oracle, scan_checks, summary
from ..contract import require


def validate(data):
    info,inputs = data["metadata"],data["inputs"]
    require(info["inputs"]==digest(canonical(inputs)) and
            info["collector"]==study.collector(),"collector or input drift")
    tools = inputs["tools"]
    require(set(tools)==set(study.NAMES) and tools["Slop"]==tools["Copy"] and
            tools["Slop"]["normalized"]!=tools["Prior"]["normalized"],"wrong compilers")
    keys = set()
    for case,src,flags,arg,packet,answer in checksum.cases():
        row = inputs["cases"][case]
        require(row["flags"]==flags and row["arg"]==arg and row["source"]==summary(src) and
                row["input"]==summary(packet) and row["output"]==summary(answer),"different workload")
        p = row["programs"]
        require(set(p)==set(study.NAMES) and p["Slop"]==p["Copy"] and p["Slop"]!=p["Prior"] and
                p["Slop"]["bytes"]==p["Prior"]["bytes"] and
                0<=row["offset"]<=p["Prior"]["bytes"]-4-len(study.PRIOR),"invalid program pair")
        keys.update(("build/"+case,"run/"+case))
    require(len(keys)==2*len(inputs["cases"])==14,"wrong cases")
    require([run["seed"] for run in data["runs"]]==[*study.SEEDS,0],"wrong schedules")
    for run in data["runs"]:
        host = run["host"]
        require(host["samples"]==digest(canonical(run["rows"])) and host["cpu"]==info["cpu"],
                "changed measurements")
    return sorted(keys)


def replay(data):
    keys = validate(data)
    results = analysis.counters(keys,data["runs"][-1])
    trials = [analysis.schedule(keys,run) for run in data["runs"][:-1]]
    for k,v in results.items():
        v["timings"] = [r[k+"/Prior"] for r in trials]
        v["copies"] = [r[k+"/Copy"] for r in trials]
        v["time"] = analysis.direction(v["timings"]) if analysis.direction(v["copies"])=="open" else "open"
    return results


def table(results):
    return analysis.table(results).replace("Slop instructions","Metal instructions")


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
        require(counts["Prior"]-counts["Slop"]==study.delta(len(code)-4),"unexpected startup delta")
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
