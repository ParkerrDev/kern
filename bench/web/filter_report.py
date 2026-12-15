"""Check both named integer studies, the SDK binaries and every optimized listing."""
import argparse
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from statistics import median

import filter_build as fb
import filter_runs as runs
from scan_report import table

ROOT = fb.SRC / "history/named-simd"
FILES = ("builds.json", "code.json", "runs.json", "repeat.json")
LABELS = dict(node="Node", chromium="Chromium", firefox="Firefox", webkit="WebKit")
MARK = "<!-- named-simd results -->\n\n"


def check_build(build, code):
    modules = build["modules"]
    if build["sources"] != fb.sources() or build["baseline"] != fb.BASE or tuple(modules) != fb.NAMES:
        raise ValueError("Named map inputs changed")
    if modules["Copy"] != modules["Slop"] or modules["C"] != modules["C++"]:
        raise ValueError("Duplicate binaries differ")
    if len({v["sha256"] for v in modules.values()}) != len(modules)-2:
        raise ValueError("Unexpected identical filter binaries")
    # Preserve the exact measured SDK when a later compiler changes
    # the named median. The new distribution has its own replay.
    prior = ROOT.parent/"c8d9b23"
    sdk = json.loads((prior/"footprint.json").read_text())["current"]
    if sdk["sha256"] != "4a81bc08437b3e0aafcd7de359f97ed56ad67d34e292354fc91a206f0aa40001":
        raise ValueError("Changed c8d9b23 SDK")
    current = sdk["modules"]
    for name, suffix in (("Prior",""), ("Slop","-simd")):
        file = current["filters-batch"+suffix+".wasm"]
        if any(modules[name][k] != file[k] for k in ("sha256","bytes")):
            raise ValueError("SDK filter mismatch")
    digests = set()
    for name, module in modules.items():
        if module["bytes"] < 1 or tuple(module["maps"]) != tuple(fb.ARITY):
            raise ValueError("Missing named map")
        for key, fn in module["maps"].items():
            if name not in fb.PEERS and (fn["export"] != "map."+key or fn["vectors"] != int(name!="Prior")):
                raise ValueError("Unexpected SIMD store or export")
            digest = fn["listing"]
            digests.add(digest)
            lines = code.get(digest, [])
            if not lines or fb.identity(("\n".join(lines)+"\n").encode())["sha256"] != digest:
                raise ValueError("Changed optimized listing")
            if not 0 <= int(lines[-1].split()[0],16) < fn["instructions"]:
                raise ValueError("Invalid optimized size")
    if digests != code.keys():
        raise ValueError("Orphan listing")


def check_run(data, modules, versions):
    if data["modules"] != {k:v["sha256"] for k,v in modules.items()}:
        raise ValueError("Changed timed binary")
    host = data["conditions"]
    if (len(data["affinity"]) != 1 or host["samples"] < 2 or host["acceptance"] != "NOT_RUN"
            or not isinstance(host["risks"],list) or not isinstance(host["gaps"],list)):
        raise ValueError("Missing run conditions")
    if (data["rows"],data["passes"]) != (runs.ROWS,runs.PASSES) or tuple(data["engines"]) != runs.SIDES:
        raise ValueError("Missing schedule or changed rows")
    if data["orders"] != {s:runs.orders(i) for i,s in enumerate(runs.SIDES)}:
        raise ValueError("Unexpected trial order")
    for i, side in enumerate(runs.SIDES):
        step = -1 if i else 1
        tests = data["engines"][side]
        if tuple(tests) != runs.ENGINES[::step]:
            raise ValueError("Wrong engine order")
        for engine, trial in tests.items():
            if not trial["version"] or versions.setdefault(engine,trial["version"]) != trial["version"]:
                raise ValueError("Engine changed")
            if tuple(trial["creation"]) != runs.NAMES[::step] or tuple(trial["results"]) != tuple(fb.ARITY)[::step]:
                raise ValueError("Creation order changed")
            for key, row in trial["results"].items():
                n = len(runs.NAMES)
                words = runs.ROWS*fb.ARITY[key]*(2 if key.endswith("64") else 1)+4
                if row["checkedWords"] != words*n*(n+2) or tuple(row["samples"]) != runs.NAMES[::step]:
                    raise ValueError("Missing checked words or variant")
                for values in row["samples"].values():
                    if len(values) != n or any(type(t) not in (int,float) or not isfinite(t) or t<0 for t in values):
                        raise ValueError("Missing or invalid sample")


def validate(root=ROOT, rebuilt=False):
    digest = "".join(f"{sha256((root/name).read_bytes()).hexdigest()}  {name}\n" for name in FILES)
    if (root/"SHA256SUMS").read_text() != digest:
        raise ValueError("Changed filter archive")
    build, code, first, repeat = [json.loads((root/f).read_text()) for f in FILES]
    if rebuilt and any((fb.HERE/f).read_bytes() != (root/f).read_bytes() for f in FILES[:2]):
        raise ValueError("Rebuilt map binaries or optimized code changed")
    check_build(build,code)
    versions = {}
    for sample in (first, repeat):
        check_run(sample,build["modules"],versions)
    if first["affinity"] != repeat["affinity"] or first["engines"] == repeat["engines"]:
        raise ValueError("Different CPU or duplicated repeat")
    return build, [first,repeat], versions


def windows(trials, engine, key):
    for run in trials:
        for side in runs.SIDES:
            samples = run["engines"][side][engine]["results"][key]["samples"]
            yield {name:median(values) for name,values in samples.items()}


def verdict(groups, prior=False):
    outcomes = []
    for m in groups:
        other = m["Prior"] if prior else min(m[n] for n in fb.PEERS)
        gap = max(abs(m["Slop"]-m["Copy"]),abs(m["C"]-m["C++"]))
        delta = other-m["Slop"]
        outcomes.append("tie" if delta == 0 else "uncertain" if abs(delta)<=gap else "lead" if delta>0 else "loss")
    return outcomes[0] if len(set(outcomes))==1 else "uncertain"


def summary(trials):
    for engine in runs.ENGINES:
        for key in fb.ARITY:
            groups = list(windows(trials, engine, key))
            yield [LABELS[engine], key, verdict(groups,True), verdict(groups),
                   *[f'{100*(m["Slop"]/m["Prior"]-1):+.1f}%' for m in groups]]


def render(root=ROOT, rebuilt=False):
    build, trials, versions = validate(root, rebuilt)
    rows = list(summary(trials))
    totals = [[label,*[sum(row[i]==v for row in rows) for v in ("lead","tie","uncertain","loss")]]
              for i,label in ((2,fb.BASE[:7]),(3,"Fastest peer"))]
    parts = ["## Results for 32 engine and filter pairs",
             table(["Comparison","Leads","Ties","Uncertain","Losses"],totals),
             "A lead or loss requires the same direction in all four schedules and a gap strictly larger "
             "than both differences between identical binaries in each schedule. A tie requires exact "
             "equality in all four. Everything else is uncertain. This is a descriptive check. It does "
             "not estimate statistical significance. The fastest peer may change in each schedule.",
             "The last four columns show the change in median time from "+fb.BASE[:7]+". Negative means "
             "less time. F and R denote forward and reverse order.",
             table(["Engine","Filter","Previous","Fastest peer","1 F","1 R","2 F","2 R"],rows),
             "## Runtime and machine code",
             ", ".join(LABELS[k]+" "+v for k,v in versions.items())+". "+
             "The table gives Wasm module size and Node optimized instruction bytes per exported loop "
             "on "+build["machine"]+" with V8 "+build["versions"]["v8"]+". Separately compiled callees "
             "are excluded. The [listings](history/named-simd/code.json) use the hashes in the "
             "[build manifest](history/named-simd/builds.json).",
             table(["Build","Wasm bytes",*fb.ARITY],[[n,m["bytes"],*[v["instructions"] for v in m["maps"].values()]]
                   for n,m in build["modules"].items() if n!="Copy"])]
    for i,run in enumerate(trials):
        host = run["conditions"]
        parts += [f"## Run {i+1}", f'CPU {run["affinity"][0]}, {host["samples"]} observations. '+
                  "Flags include "+(", ".join(host["risks"]) or "none recorded")+". "+
                  "Coverage gaps include "+(", ".join(host["gaps"]) or "none recorded")+". "+
                  "Local measurement only. No external acceptance test ran.",
                  "Medians in milliseconds per 32 resets and calls. Reset measures the copies alone. "
                  "Each table contains all 10 rounds per row in its median, including outliers."]
        for side in runs.SIDES:
            measurements = []
            for engine in runs.ENGINES:
                for key in fb.ARITY:
                    row = run["engines"][side][engine]["results"][key]["samples"]
                    measurements.append([LABELS[engine],key,*[round(median(row[n]),4) for n in runs.NAMES]])
            parts += ["### "+side.title(),table(["Engine","Filter",*runs.NAMES],measurements)]
    return "\n\n".join(parts)


def published():
    parts = (fb.SRC/"named-simd.md").read_text().split(MARK)
    if len(parts)!=2 or render()+"\n" != parts[1]:
        raise ValueError("Named filter tables changed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input",type=Path,default=ROOT)
    cli.add_argument("--rebuilt",action="store_true")
    args = cli.parse_args()
    print(render(args.input,args.rebuilt))
