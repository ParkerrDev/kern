"""Validate the archived group checks, historical loops and prepared timings."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from statistics import median

from byte_report import verdict,OUTCOMES
from filter_report import LABELS,windows
from pair_report import read,check_listings
import rolling_runs as b
import rolling_blocks as blocks
import rolling_pilot as pilot
from scan_report import table

ROOT = b.SRC/"history/rolling"
MARK = "<!-- rolling tables -->\n\n"
TAGS = {"probe":b.PROBE,"blocks":blocks.NAMES,"first":b.FINAL,"second":b.FINAL}
FILES = ("builds.json","code.json.gz",*(f"{w}-{tag}.json" for w in b.WIDTHS for tag in ("pilot",*TAGS)))
ANSWERS = {"i32":(3647415439,2966559312,3977580028),"i64":(1121905175,3975279526,3109659778)}
SHORT = {"i32":(3366019222,3465822128,3464788051),"i64":(1623377714,344320940,3416405406)}


def rebuild():
    builds,code = {},{}
    for word in b.WIDTHS:
        folder = b.HERE/word
        meta = read(folder/"builds.json")
        code.update(read(folder/"code.json"))
        for name in blocks.VARIANTS:
            meta["modules"][name] = b.inspect(folder/(name+".wasm"),{"batch":"map.push"},code,1)
        builds[word] = meta
    return builds,code


def manifest(folder):
    return "".join(f"{sha256((folder/f).read_bytes()).hexdigest()}  {f}\n" for f in FILES)


def archive(folder):
    folder.mkdir(parents=True)
    builds,code = rebuild()
    (folder/"builds.json").write_text(json.dumps(builds,indent=2)+"\n")
    raw = json.dumps(code,separators=(",",":")).encode()
    (folder/"code.json.gz").write_bytes(gzip.compress(raw,mtime=0))
    for word in b.WIDTHS:
        (folder/f"{word}-pilot.json").write_bytes((b.HERE/word/"pilot.json").read_bytes())
        for tag in TAGS:
            (folder/f"{word}-{tag}.json").write_bytes((b.HERE/word/tag/"runs.json").read_bytes())
    (folder/"SHA256SUMS").write_text(manifest(folder))


def check_build(builds,code):
    old = read(b.SRC/"unroll-forward.json")["modules"]
    versions = builds["i32"]["versions"]
    names = ("Prior",*b.probes.PROBES,"Slop","Default",*b.PEERS,*blocks.VARIANTS)
    if tuple(builds)!=tuple(b.WIDTHS) or not all(versions.get(t) for t in
            ("node","v8","rustc","clang","clang++","asc","zig","wasm2wat","wat2wasm","wasm-ld")):
        raise ValueError("Incomplete builds")
    for word,meta in builds.items():
        modules = meta["modules"]
        if (meta["previous"]!=b.BASE or meta["sources"]!=b.sources() or meta["versions"]!=versions
                or meta["machine"]!="x86_64" or tuple(modules)!=names):
            raise ValueError("Changed build inputs")
        for name,key in {"Prior":"Grouped","Default":"Kern",**{n:n+" loop" for n in b.PEERS}}.items():
            if any(modules[name][k]!=old[word][key][k] for k in ("bytes","sha256")):
                raise ValueError("Historical module changed")
        if modules["C"]!=modules["C++"] or len({m["sha256"] for m in modules.values()})!=len(names)-1:
            raise ValueError("Different controls or repeated programs")
        for name,module in modules.items():
            fn = module["maps"]["batch"]
            if (fn["export"]!=b.symbols(name,meta["rust"])["batch"] or fn["vectors"]
                    or fn["wat"]["bytes"]<=0 or module["bytes"]<=0):
                raise ValueError("Wrong map")
    check_listings({(w,n):m for w,meta in builds.items() for n,m in meta["modules"].items()},code)


def check_trial(word,trial,names,reverse,small=False):
    n = len(names)
    order = names[::-1] if reverse else names
    cases = b.KEYS[::-1] if reverse else b.KEYS
    if tuple(trial["creation"])!=order or tuple(trial["results"])!=cases:
        raise ValueError("Wrong instance or fixture order")
    hashes = SHORT if small else ANSWERS
    rejected = (0,43244,262125) if small else (0,86484,524688)
    rows = pilot.ROWS if small else b.ROWS
    words = rows*b.WIDTHS[word]//4+4
    for i,key in enumerate(b.KEYS):
        row = trial["results"][key]
        if (row["hash"]!=hashes[word][i] or row["rejected"]!=rejected[i] or
                row["checkedWords"]!=words*n*(n+2) or tuple(row["samples"])!=order):
            raise ValueError("Changed answers or incomplete checks")
        for group in row["samples"].values():
            if len(group)!=n or any(type(t) not in (float,int) or not isfinite(t) or t<0 for t in group):
                raise ValueError("Invalid timing")


def check_run(word,tag,data,meta,versions):
    names = TAGS[tag]
    specs = {}
    for name in names:
        module = meta["modules"][name.removesuffix(" B")]
        specs[name] = dict(bytes=module["bytes"],sha256=module["sha256"],base=131072 if name in b.PEERS else 0,
                           exports=b.symbols(name,meta["rust"]))
    inputs = blocks.sources() if tag=="blocks" else b.sources()
    if (data["sources"]!=inputs or data["modules"]!=specs or data["rows"]!=b.ROWS or data["passes"]!=1
            or tuple(data["engines"])!=b.r.SIDES or len(data["affinity"])!=1
            or data["orders"]!={s:b.r.orders(names,i) for i,s in enumerate(b.r.SIDES)}):
        raise ValueError("Changed timing protocol")
    host = data["conditions"]
    if (host["samples"]<2 or host["acceptance"]!="NOT_RUN" or not isinstance(host["risks"],list)
            or not isinstance(host["gaps"],list)):
        raise ValueError("Missing host observations")
    for i,side in enumerate(b.r.SIDES):
        results = data["engines"][side]
        if tuple(results)!=(b.r.ENGINES[::-1] if i else b.r.ENGINES):
            raise ValueError("Changed engine order")
        for engine,trial in results.items():
            if not trial["version"] or versions.setdefault(engine,trial["version"])!=trial["version"]:
                raise ValueError("Different runtime")
            check_trial(word,trial,names,i)


def validate(folder=ROOT,rebuilt=False):
    if (folder/"SHA256SUMS").read_text()!=manifest(folder):
        raise ValueError("Changed raw data")
    builds = read(folder/"builds.json")
    code = json.loads(gzip.decompress((folder/"code.json.gz").read_bytes()))
    check_build(builds,code)
    if rebuilt and rebuild()!=(builds,code):
        raise ValueError("Rebuilt modules or listings differ")
    runs,versions,cpus = {},{},set()
    for word,meta in builds.items():
        short = read(folder/f"{word}-pilot.json")
        if short["version"]!=meta["versions"]["node"]:
            raise ValueError("Different pilot host")
        check_trial(word,short,pilot.NAMES,False,True)
        runs[word] = {}
        for tag in TAGS:
            data = read(folder/f"{word}-{tag}.json")
            check_run(word,tag,data,meta,versions)
            cpus.update(data["affinity"])
            runs[word][tag] = data
        if runs[word]["first"]["engines"]==runs[word]["second"]["engines"]:
            raise ValueError("Repeated trial")
    if len(cpus)!=1 or versions["node"]!=builds["i32"]["versions"]["node"]:
        raise ValueError("Different CPU or code host")
    return runs,builds,versions


def comparisons(runs):
    for word,group in runs.items():
        trials = [group["first"],group["second"]]
        for engine,label in LABELS.items():
            for key in b.KEYS:
                medians = list(windows(trials,engine,key))
                best = {n for m in medians for n in b.PEERS if m[n]==min(m[p] for p in b.PEERS)}
                zeros = sum(v.count(0) for t in trials for side in t["engines"].values()
                            for v in side[engine]["results"][key]["samples"].values())
                outcomes = ["uncertain" if zeros else verdict(medians,names,b)
                            for names in (["Prior"],["Default"],b.PEERS)]
                yield [word,label,key,*outcomes,", ".join(sorted(best)),zeros]


def render(folder=ROOT,rebuilt=False):
    runs,builds,versions = validate(folder,rebuilt)
    rows = list(comparisons(runs))
    totals = []
    for i,label in enumerate(("58a6239 grouped","Default","Fastest peer"),3):
        counts = Counter(row[i] for row in rows)
        totals.append([label,*(counts[k] for k in OUTCOMES)])
    parts = ["## Results across 24 cases",
             table(["Grouped Slop against","Leads","Ties","Uncertain","Losses"],totals),
             table(["Width","Engine","Input","Prior","Default","Peers","Fastest at least once","Zero samples"],rows),
             "## Module and instruction bytes",
             "Each module includes the state methods. The instruction columns measure only the batch "
             "function in Node’s TurboFan. Called functions have their own code.",
             table(["Program","i32 Wasm","i32 instructions","i64 Wasm","i64 instructions"],
                   [[name,*(v for meta in builds.values() for m in [meta["modules"][name]]
                            for v in (m["bytes"],m["maps"]["batch"]["instructions"]))]
                    for name in builds["i32"]["modules"]]),
             "## Recorded conditions",
             ", ".join(LABELS[e]+" "+versions[e] for e in b.r.ENGINES)+". "
             "Each file includes the sampling gaps. No external acceptance test ran.",
             table(["Raw samples","CPU","Observations","Flags"],
                   [[f"[{w} {tag}](history/rolling/{w}-{tag}.json)",d["affinity"][0],
                     d["conditions"]["samples"],", ".join(d["conditions"]["risks"]) or "None recorded"]
                    for w,group in runs.items() for tag,d in group.items()]),
             "## Median milliseconds per prepared call",
             "Each cell summarizes six samples for the exploratory loops and ten for the peer comparisons. "
             "B marks a separate instance of the same binary."]
    for tag,names in TAGS.items():
        for side in b.r.SIDES:
            block = []
            for word,group in runs.items():
                for engine,label in LABELS.items():
                    for key in b.KEYS:
                        samples = group[tag]["engines"][side][engine]["results"][key]["samples"]
                        block.append([word,label,key,*(f"{median(samples[n]):.3f}" for n in names)])
            parts.extend([f"### {tag.title()} run, {side} order",table(["Width","Engine","Input",*names],block)])
    return "\n\n".join(parts)


def published():
    parts = (b.SRC/"rolling.md").read_text().split(MARK)
    if len(parts)!=2 or parts[1]!=render()+"\n":
        raise ValueError("Changed rolling tables")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input",type=Path,default=ROOT)
    cli.add_argument("--archive",action="store_true")
    cli.add_argument("--rebuilt",action="store_true")
    args = cli.parse_args()
    if args.archive:
        archive(args.input)
    print(render(args.input,args.rebuilt))
