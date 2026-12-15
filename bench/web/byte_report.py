"""Replay the six packed byte maps and their independently compiled peers."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path

from build import SRC
import byte_build as b
from filter_report import LABELS, windows
import pair_report as prior
import pair_runs as r
from scan_report import table

ROOT = SRC/"history/byte-maps"
MARK = "<!-- byte results -->\n\n"
TRIALS = ("first","second")
FILES = ("builds.json","code.json",*(tag+".json" for tag in TRIALS))
# FNV-1a of each expected compacted input, including its 16-byte guard.
HASHES = dict(clip=1902538337,lower=2439840177,middle=3758577478,ascending=779173298,
              choose=98278401,intensity=3495343306)
OUTCOMES = ("lead","tie","uncertain","loss")


def archive(target, folders,study=b):
    target.mkdir(parents=True)
    for name in FILES[:2]:
        (target/name).write_bytes((study.COMPILED/name).read_bytes())
    for tag,folder in zip(TRIALS,folders,strict=True):
        (target/(tag+".json")).write_bytes((folder/"runs.json").read_bytes())
    (target/"SHA256SUMS").write_text("".join(
        f"{sha256((target/f).read_bytes()).hexdigest()}  {f}\n" for f in FILES))


def released_sdk(study):
    if study is b:
        release = ROOT.parent/"02fe899"
        pinned = {"footprint.json":"6abd5adf326299880fa665768aa21054aa2b264c3ad57a892bc6b8401d5f1cce",
              "sdk-v8.json":"b5ea1dcda0adcf043529e8a90b726ac12e60173db6d104d3c2cee3152a9ce0d2"}
    else:
        release = ROOT.parent/"0ff9a8c"
        pinned = {"footprint.json":"babdb4801c639d982bc99d3294d86ebc6e82398a7a83582e94dd9bc616ca5fc4",
                  "sdk-v8.json":"dbed1a2f825678e457bbc10b30f863232a888fad7695afde6e7d998e1b43c278"}
    for name,digest in pinned.items():
        if sha256((release/name).read_bytes()).hexdigest()!=digest:
            raise ValueError(f"Changed {release.name} SDK evidence")
    return prior.read(release/"footprint.json")["current"]["modules"]


def check_build(meta,code,study=b):
    modules = meta["modules"]
    if tuple(modules)!=study.NAMES or meta["sources"]!=study.sources() or meta["machine"]!="x86_64":
        raise ValueError("Changed byte map sources or target")
    if not all(meta["versions"].get(t) for t in ("clang","clang++","rustc","zig","asc","wasm-ld","node","v8")):
        raise ValueError("Missing compiler version")
    sdk = released_sdk(study)
    for name,suffix in (("Slop","-simd"),("Scalar","")):
        ref = sdk["filters-batch-u8"+suffix+".wasm"]
        if any(modules[name][k]!=ref[k] for k in ("bytes","sha256")):
            raise ValueError("SDK byte module changed")
    for copy,original in {**study.COPIES,"Reset":"Slop"}.items():
        if modules[copy]!=modules[original]:
            raise ValueError("Different control programs")
    if len({m["sha256"] for m in modules.values()})!=len(study.NAMES)-len(study.COPIES)-1:
        raise ValueError("Unexpected duplicate binary")
    for name,m in modules.items():
        if tuple(m["maps"])!=tuple(b.KEYS):
            raise ValueError("Incomplete filter set")
        for key,fn in m["maps"].items():
            if name in ("Slop","Scalar") and (fn["export"]!="map."+key or fn["vectors"]!=int(name=="Slop")):
                raise ValueError("Unexpected lowering")
    prior.check_listings(modules,code)
    return modules


def specs(modules,study=b):
    return {k:dict(bytes=v["bytes"],sha256=v["sha256"],
                   base=131072 if study.COPIES.get(k,k) in getattr(study,"PEERS",b.fb.PEERS) else 0,
                   exports={key:fn["export"] for key,fn in v["maps"].items()}) for k,v in modules.items()}


def check_run(data,modules,versions,study=b):
    keys = getattr(study,"KEYS",b.KEYS)
    passes = getattr(study,"PASSES",r.PASSES)
    if (data["sources"]!=study.sources() or data["modules"]!=specs(modules,study)
            or (data["rows"],data["passes"])!=(r.ROWS,passes) or tuple(data["engines"])!=r.SIDES
            or data["orders"]!={s:r.orders(study.NAMES,i) for i,s in enumerate(r.SIDES)}):
        raise ValueError("Changed byte protocol")
    host = data["conditions"]
    if (len(data["affinity"])!=1 or host["samples"]<2 or host["acceptance"]!="NOT_RUN"
            or not isinstance(host["risks"],list) or not isinstance(host["gaps"],list)):
        raise ValueError("Missing observations")
    n = len(study.NAMES)
    for i,side in enumerate(r.SIDES):
        step = -1 if i else 1
        tests = data["engines"][side]
        if tuple(tests)!=r.ENGINES[::step]:
            raise ValueError("Changed engine order")
        for engine,trial in tests.items():
            if not trial["version"] or versions.setdefault(engine,trial["version"])!=trial["version"]:
                raise ValueError("Changed engine")
            if tuple(trial["creation"])!=study.NAMES[::step] or tuple(trial["results"])!=tuple(keys)[::step]:
                raise ValueError("Changed order")
            for key,row in trial["results"].items():
                count = (r.ROWS*keys[key]+16)*n*(n+2)
                if (row["checkedBytes"]!=count or row["hash"]!=HASHES[key]
                        or tuple(row["samples"])!=study.NAMES[::step]):
                    raise ValueError("Incomplete byte checks")
                for values in row["samples"].values():
                    if len(values)!=n or any(type(t) not in (float,int) or not isfinite(t) or t<0 for t in values):
                        raise ValueError("Invalid timing")


def validate(root=ROOT,rebuilt=False,study=b):
    meta,code = prior.read_archive(root,FILES,study.COMPILED,rebuilt)
    modules = check_build(meta,code,study)
    versions, trials = {}, []
    for tag in TRIALS:
        data = json.loads((root/(tag+".json")).read_text())
        check_run(data,modules,versions,study)
        if versions["node"]!=meta["versions"]["node"]:
            raise ValueError("Different Node engine for the code listing")
        if trials and (trials[0]["affinity"]!=data["affinity"] or trials[0]["engines"]==data["engines"]):
            raise ValueError("Expected distinct repetitions on the same CPU")
        trials.append(data)
    return modules,trials,versions


def verdict(schedules,other,study=b):
    outcomes = set()
    for window in schedules:
        fastest = min(window[k] for k in other)
        gap = max(abs(window[k]-window[v]) for k,v in study.COPIES.items())
        delta = fastest-window["Slop"]
        outcomes.add("tie" if delta==0 else "uncertain" if abs(delta)<=gap
                     else "lead" if delta>0 else "loss")
    return outcomes.pop() if len(outcomes)==1 else "uncertain"


def comparisons(trials,study=b):
    for engine,label in LABELS.items():
        for key in b.KEYS:
            group = list(windows(trials,engine,key))
            peers = [n for n in b.fb.PEERS if any(m[n]==min(m[x] for x in b.fb.PEERS) for m in group)]
            yield [label,key,verdict(group,["Scalar"],study),verdict(group,b.fb.PEERS,study),", ".join(peers)]


def render(root=ROOT,rebuilt=False,study=b):
    modules,trials,versions = validate(root,rebuilt,study)
    rows = list(comparisons(trials,study))
    totals = []
    for i,name in ((2,"Scalar Slop"),(3,"Fastest peer")):
        count = Counter(row[i] for row in rows)
        totals.append([name,*(count[k] for k in OUTCOMES)])
    history = study.HERE.name
    parts = ["## Results across 24 engine and filter pairs",
             table(["Slop SIMD against","Leads","Ties","Uncertain","Losses"],totals),
             table(["Engine","Filter","Against scalar","Against peers","Peers fastest at least once"],rows),
             "## Module size and optimized code",
             "The first column of sizes counts uncompressed module bytes. The filter columns give "
             "the byte length of Node’s optimized instructions for each map, including checks and tails. "
             "Slop also ships checked scalar calls.",
             table(["Program","Wasm",*b.KEYS],
                   [[name,m["bytes"],*(f["instructions"] for f in m["maps"].values())]
                    for name,m in modules.items() if name not in (*study.COPIES,"Reset")]),
             "## Run conditions",
             ", ".join(LABELS[e]+" "+versions[e] for e in r.ENGINES)+". "
             "Each file lists monitoring gaps. No external acceptance test ran.",
             table(["Samples","CPU","Host observations","Flags"],
                   [[f"[{tag}](history/{history}/{tag}.json)",trial["affinity"][0],
                     trial["conditions"]["samples"],", ".join(trial["conditions"]["risks"]) or "None recorded"]
                    for tag,trial in zip(TRIALS,trials,strict=True)]),
             "## Median milliseconds for 32 passes",
             f"Each entry is the median of {len(study.NAMES)} samples, including the input reset. "
             "Zero can mean a sample fell below the timer resolution. Reset measures the copy alone."]
    for tag,trial in zip(TRIALS,trials,strict=True):
        for side in r.SIDES:
            block = []
            for engine,label in LABELS.items():
                for key in b.KEYS:
                    samples = trial["engines"][side][engine]["results"][key]["samples"]
                    block.append([label,key,*(f"{r.median(samples[n]):.3f}" for n in study.NAMES)])
            parts.extend([f"### {tag.title()} run, {side} order",table(["Engine","Filter",*study.NAMES],block)])
    return "\n\n".join(parts)


def published():
    parts = (SRC/"byte-maps.md").read_text().split(MARK)
    if len(parts)!=2 or render()+"\n"!=parts[1]:
        raise ValueError("Byte results changed")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input",type=Path,default=ROOT)
    cli.add_argument("--archive",nargs=2,type=Path,metavar=("FIRST","SECOND"))
    cli.add_argument("--rebuilt",action="store_true")
    args = cli.parse_args()
    if args.archive:
        archive(args.input,args.archive)
    print(render(args.input,args.rebuilt))
