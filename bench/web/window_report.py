"""Replay control instances, source variants and conditional window trials."""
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
from rolling_report import ANSWERS
from scan_report import table
import window_listing as jsc
import window_runs as b
from window_runs import old,probes,variants,r

ROOT = b.SRC/"history/window"
MARK = "<!-- window results -->\n\n"
TAGS = dict(probes=probes,variants=variants,first=b,second=b)
FILES = ("builds.json","code.json.gz","webkit.json.gz",*(f"{w}-{t}.json" for w in old.WIDTHS for t in TAGS))
HASHES = {w:dict(zip(b.KEYS,(*ANSWERS[w],*more),strict=True)) for w,more in
          (("i32",(350594863,905165520)),("i64",(3602538391,3579246587)))}
REJECTED = dict(zip(b.KEYS,(0,86484,524688,12,old.ROWS),strict=True))


def rebuild(here=b.HERE):
    builds,code = {},{}
    for word in old.WIDTHS:
        folder = here/word
        builds[word] = read(folder/"builds.json")
        code.update(read(folder/"code.json"))
    return builds,code


def webkit(builds):
    return {w:jsc.capture(b.HERE/w,m["modules"]) for w,m in builds.items()}


def manifest(folder,files=FILES):
    return "".join(f"{sha256((folder/f).read_bytes()).hexdigest()}  {f}\n" for f in files)


def archive(folder,*,here=b.HERE,tags=TAGS,files=FILES,capture=webkit,collect=rebuild):
    folder.mkdir(parents=True)
    builds,code = collect(here)
    (folder/"builds.json").write_text(json.dumps(builds,indent=2)+"\n")
    for file,data in (("code",code),("webkit",capture(builds))):
        raw = json.dumps(data,separators=(",",":")).encode()
        (folder/(file+".json.gz")).write_bytes(gzip.compress(raw,mtime=0))
    for word in old.WIDTHS:
        for tag in tags:
            (folder/f"{word}-{tag}.json").write_bytes((here/word/tag/"runs.json").read_bytes())
    (folder/"SHA256SUMS").write_text(manifest(folder,files))


def check_build(builds,code,optimized):
    historical = read(ROOT.parent/"rolling/builds.json")
    names = ("Prior",*probes.PROBES,*variants.VARIANTS,"Slop",*b.PEERS)
    if tuple(builds)!=tuple(old.WIDTHS) or tuple(optimized)!=tuple(builds):
        raise ValueError("Missing builds")
    for word,meta in builds.items():
        ref = historical[word]
        modules = meta["modules"]
        if (meta["previous"]!=probes.BASE or meta["sources"]!=b.sources() or meta["versions"]!=ref["versions"]
                or meta["machine"]!="x86_64" or tuple(modules)!=names or meta["rust"]!=ref["rust"]):
            raise ValueError("Different build inputs")
        source = (b.SRC/"events.c").read_text()
        if word=="i32":
            source = source.replace("long long word","int word")
        if b.identity((source+"\n"+(b.SRC/"window.c.in").read_text()).encode())!=meta["generated"]:
            raise ValueError("Changed C strategies")
        for name in ("Prior",*old.PEERS):
            if modules[name]!=ref["modules"]["Slop" if name=="Prior" else name]:
                raise ValueError("Historical binary or code changed")
        if modules["C"]!=modules["C++"] or len({m["sha256"] for m in modules.values()})!=len(names)-1:
            raise ValueError("Changed binary controls")
        for name,module in modules.items():
            fn = module["maps"]["batch"]
            if (fn["export"]!=b.symbols(name,meta["rust"])["batch"] or fn["vectors"]
                    or fn["wat"]["bytes"]<=0 or module["bytes"]<=0):
                raise ValueError("Wrong batch function")
        if tuple(optimized[word])!=jsc.NAMES:
            raise ValueError("Missing WebKit code")
        for name,data in optimized[word].items():
            jsc.check(data,modules[name])
    check_listings({(w,n):m for w,meta in builds.items() for n,m in meta["modules"].items()},code)


def check_run(word,tag,data,meta,versions):
    study = TAGS[tag]
    engines = variants.ENGINES if study is variants else r.ENGINES
    check_samples(word,study,engines,b.PEERS,data,meta,versions,HASHES[word],REJECTED)


def check_samples(word,study,engines,peers,data,meta,versions,answers,rejected):
    names,keys = study.NAMES,study.KEYS
    specs = {}
    for name in names:
        key = name.removesuffix(" B")
        module = meta["modules"][key]
        specs[name] = dict(bytes=module["bytes"],sha256=module["sha256"],base=131072 if key in peers else 0,
                           exports=b.symbols(key,meta["rust"]))
    if (data["sources"]!=study.sources() or data["modules"]!=specs or data["rows"]!=old.ROWS
            or data["passes"]!=1 or tuple(data["engines"])!=r.SIDES or len(data["affinity"])!=1
            or data["orders"]!={s:r.orders(names,i) for i,s in enumerate(r.SIDES)}):
        raise ValueError("Changed timing protocol")
    host = data["conditions"]
    if (host["samples"]<2 or host["acceptance"]!="NOT_RUN" or not isinstance(host["risks"],list)
            or not isinstance(host["gaps"],list)):
        raise ValueError("Missing host observations")
    n = len(names)
    checked = (old.ROWS*old.WIDTHS[word]//4+4)*n*(n+2)
    for i,side in enumerate(r.SIDES):
        results,step = data["engines"][side],(-1 if i else 1)
        if tuple(results)!=engines[::step]:
            raise ValueError("Changed engine order")
        for engine,trial in results.items():
            if not trial["version"] or versions.setdefault(engine,trial["version"])!=trial["version"]:
                raise ValueError("Different runtime")
            if tuple(trial["creation"])!=names[::step] or tuple(trial["results"])!=keys[::step]:
                raise ValueError("Different module or fixture order")
            for key,row in trial["results"].items():
                if (row["hash"]!=answers[key] or row["rejected"]!=rejected[key] or
                        row["checkedWords"]!=checked or tuple(row["samples"])!=names[::step]):
                    raise ValueError("Wrong answer or incomplete checks")
                for group in row["samples"].values():
                    if len(group)!=n or any(type(t) not in (float,int) or not isfinite(t) or t<0 for t in group):
                        raise ValueError("Invalid timing")



def validate(folder=ROOT,rebuilt=False,with_webkit=False):
    if (folder/"SHA256SUMS").read_text()!=manifest(folder):
        raise ValueError("Changed archive")
    builds = read(folder/"builds.json")
    code,optimized = [json.loads(gzip.decompress((folder/f).read_bytes())) for f in FILES[1:3]]
    check_build(builds,code,optimized)
    if rebuilt and rebuild()!=(builds,code):
        raise ValueError("Rebuild differs")
    if with_webkit and webkit(builds)!=optimized:
        raise ValueError("WebKit disassembly differs")
    runs,versions = read_runs(folder,builds,TAGS,check_run)
    return runs,builds,versions,optimized


def read_runs(folder,builds,tags,check):
    runs,versions,cpus = {},{},set()
    for word,meta in builds.items():
        runs[word] = {}
        for tag in tags:
            data = read(folder/f"{word}-{tag}.json")
            check(word,tag,data,meta,versions)
            cpus.update(data["affinity"])
            runs[word][tag] = data
        if runs[word]["first"]["engines"]==runs[word]["second"]["engines"]:
            raise ValueError("Repeated trial")
    if len(cpus)!=1 or versions["node"]!=builds["i32"]["versions"]["node"]:
        raise ValueError("Different CPU or code host")
    return runs,versions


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
                            for names in (["Prior"],old.PEERS,b.PEERS)]
                yield [word,label,key,*outcomes,", ".join(sorted(best)),zeros]


def code_rows(builds,optimized):
    for name in builds["i32"]["modules"]:
        row = [name]
        for word,meta in builds.items():
            module = meta["modules"][name]
            row.extend((module["bytes"],module["maps"]["batch"]["instructions"]))
            if name in optimized[word]:
                row.append(sum(" cmov" in line for line in optimized[word][name]["lines"]))
            else:
                row.append("")
        yield row


def render(folder=ROOT,rebuilt=False,with_webkit=False):
    runs,builds,versions,optimized = validate(folder,rebuilt,with_webkit)
    rows = list(comparisons(runs))
    totals = []
    for i,label in enumerate(("2932f27","Original peers","All peers"),3):
        counts = Counter(row[i] for row in rows)
        totals.append([label,*(counts[k] for k in OUTCOMES)])
    parts = ["## Results across 40 cases",
             table(["Slop against","Leads","Ties","Uncertain","Losses"],totals),
             table(["Width","Engine","Input","Prior","Original peers","All peers","Fastest at least once",
                    "Zero samples"],rows),
             "## Module size and generated instructions",
             "Wasm measures the whole module in bytes. V8 counts instruction bytes in the optimized "
             "batch function. WebKit counts conditional move instructions in the optimized batch "
             "function, including all paths. An empty cell means the listing was not collected.",
             table(["Program","i32 Wasm","i32 V8","i32 WebKit","i64 Wasm","i64 V8","i64 WebKit"],
                   code_rows(builds,optimized)),
             "## Recorded conditions",
             ", ".join(LABELS[e]+" "+versions[e] for e in r.ENGINES)+". "
             "The files include monitoring gaps. No external acceptance test ran.",
             table(["Raw samples","CPU","Observations","Flags"],
                   [[f"[{w} {tag}](history/window/{w}-{tag}.json)",d["affinity"][0],
                     d["conditions"]["samples"],", ".join(d["conditions"]["risks"]) or "None recorded"]
                    for w,group in runs.items() for tag,d in group.items()]),
             "## Median milliseconds per prepared call",
             "Each cell summarizes eight exploratory or twelve final samples. B marks a second instance "
             "of the same module. Clang emitted identical modules for the original C and C++ loops."]
    return "\n\n".join(parts+sample_tables(runs,TAGS))


def sample_tables(runs,tags):
    parts = []
    for tag,study in tags.items():
        for side in r.SIDES:
            block = []
            for word,group in runs.items():
                for engine,label in LABELS.items():
                    results = group[tag]["engines"][side]
                    if engine in results:
                        for key in study.KEYS:
                            samples = results[engine]["results"][key]["samples"]
                            block.append([word,label,key,*(f"{median(samples[n]):.3f}" for n in study.NAMES)])
            parts.extend([f"### {tag.title()} run, {side} order",table(["Width","Engine","Input",*study.NAMES],block)])
    return parts


def published():
    parts = (b.SRC/"window.md").read_text().split(MARK)
    if len(parts)!=2 or parts[1]!=render()+"\n":
        raise ValueError("Changed window tables")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input",type=Path,default=ROOT)
    cli.add_argument("--archive",action="store_true")
    cli.add_argument("--rebuilt",action="store_true")
    cli.add_argument("--webkit",action="store_true")
    args = cli.parse_args()
    if args.archive:
        archive(args.input)
    print(render(args.input,args.rebuilt,args.webkit))
