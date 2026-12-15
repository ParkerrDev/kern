"""Validate the scan paths and paired timings for retrying after sparse matches."""
import argparse
from collections import Counter
from functools import partial
import gzip
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

from byte_report import OUTCOMES
from filter_report import LABELS
from pair_report import read,check_listings
from scan_report import table
import window_listing as jsc
import window_report as prior
import window_order_report as shared
import window_resume_code as code
import window_resume_trace as trace
from window_resume import old,BASE,HERE
from window_resume_code import b

ROOT = b.SRC/"history/window-resume"
MARK = "<!-- window resume results -->\n\n"
PANELS = {p+"-"+tag:(names,n) for tag,n in b.LAYOUTS.items() for p,names in b.PANELS.items()}
TAGS = {word:(*code.PROBES,*PANELS) for word in old.WIDTHS}
RAW = ("builds.json","code.json.gz","webkit.json.gz","elapsed.json",
       *(w+"-"+tag+".json" for w,tags in TAGS.items() for tag in tags))
FILES = (*RAW,"trace.json")
HASHES = {
    "i32":dict(shared.HASHES["i32"],couple=1739633127,dense=3421328908,steps=1980980176,
               patches=1999731229,salt=778486571),
    "i64":dict(shared.HASHES["i64"],couple=2269641798,dense=3038322133,steps=3296094200,
               patches=2295117794,salt=3693313676)}
REJECTED = dict(shared.REJECTED,couple=2088913,dense=2062775,steps=2031616,patches=2073851,salt=2064467)
FIELDS = {"d6efb84":("Prior",),"C resume":("C resume",),"Previous four":b.prev.PEERS,"All five":b.PEERS}


def archive(folder):
    paths = trace.collect()
    shared.archive(folder,HERE,TAGS,RAW,code.webkit)
    (folder/"trace.json").write_text(json.dumps(paths,indent=2)+"\n")
    (folder/"SHA256SUMS").write_text(prior.manifest(folder,FILES))


def check_build(builds,listings,optimized):
    counts = {w:{"Slop":2,"Half":2,"Double":8,"C resume":3 if w=="i32" else 4} for w in old.WIDTHS}
    check_programs(builds,listings,optimized,code,"Vector","Half",counts)


def check_programs(builds,listings,optimized,replay,control,selected,counts):
    study = replay.b
    previous = read(study.HISTORY/"builds.json")
    if tuple(builds)!=tuple(old.WIDTHS) or tuple(optimized)!=tuple(builds):
        raise ValueError("Missing builds")
    for word,meta in builds.items():
        modules = meta["modules"]
        if (meta["previous"]!=replay.BASE or meta["sources"]!=study.sources(0) or meta["rust"]!=getattr(study,"RUST",{})
                or meta["versions"]!=previous[word]["versions"] or meta["machine"]!="x86_64"
                or tuple(modules)!=replay.PROGRAMS or tuple(optimized[word])!=tuple(study.LAYOUTS)
                or meta["generated"]!=study.identity(study.source(word).encode())):
            raise ValueError("Changed build inputs")
        for name in ("Prior",*study.prev.PEERS):
            key = control if name=="Prior" else name
            if modules[name]!=previous[word]["modules"][key]:
                raise ValueError("Changed previous control")
        actual,probe = modules["Slop"],modules[selected[word] if isinstance(selected,dict) else selected]
        if (actual["maps"]!=probe["maps"] or actual["bytes"]!=probe["bytes"]
                or (actual==probe)!=(word=="i64")
                or len({m["sha256"] for m in modules.values()})!=len(modules)-int(word=="i64")):
            raise ValueError("Changed vector loop or duplicate module")
        for name,module in modules.items():
            fn = module["maps"]["batch"]
            if (fn["export"]!=study.w.symbols(name,meta["rust"])["batch"] or fn["wat"]["bytes"]<=0 or module["bytes"]<=0
                    or (name not in study.prev.PEERS and fn["vectors"]!=counts[word].get(name,4))):
                raise ValueError("Wrong batch function")
        for group in optimized[word].values():
            if tuple(group)!=replay.WEBKIT:
                raise ValueError("Missing WebKit listing")
            for name,data in group.items():
                jsc.check(data,modules[name])
    check_listings({(w,n):m for w,meta in builds.items() for n,m in meta["modules"].items()},listings)


def check_sdk(builds):
    path = ROOT.parent/"4cceb52/footprint.json"
    if sha256(path.read_bytes()).hexdigest()!="629edceace34090cb7a2c53c424147756aa3147b8b94d30280c360b18bed4a18":
        raise ValueError("Changed 4cceb52 SDK record")
    check_modules(builds,read(path)["current"]["modules"])


def check_modules(builds,current,baseline=BASE):
    previous = read(ROOT.parent/baseline[:7]/"footprint.json")["current"]["modules"]
    expected = dict(previous)
    for word,meta in builds.items():
        key = "rolling-batch"+("-i64" if word=="i64" else "")+"-opt-simd.wasm"
        if (meta["modules"]["Slop"]["sha256"]!=current[key]["sha256"]
                or meta["modules"]["Prior"]["sha256"]!=previous[key]["sha256"]):
            raise ValueError("Changed timed SDK module")
        expected[key] = current[key]
    if expected!=current:
        raise ValueError("Unrelated SDK module change")


def check_run(word,tag,data,meta,versions):
    check_trial(word,tag,data,meta,versions,code,PANELS,HASHES,REJECTED)


def check_trial(word,tag,data,meta,versions,replay,panels,hashes,rejected):
    source = replay.b
    if tag in panels:
        names,n = panels[tag]
        study = SimpleNamespace(NAMES=names,KEYS=source.KEYS,sources=partial(source.sources,n))
        engines = source.ENGINES
    else:
        study = replay.PROBES[tag]
        n,engines = 0,study.ENGINES
    prior.check_samples(word,study,engines,source.PEERS,data,meta,versions,hashes[word],rejected)
    if any(t["pages"]!=[1]*n for group in data["engines"].values() for t in group.values()):
        raise ValueError("Changed memory allocation")


def validate(folder=ROOT,rebuilt=False,with_webkit=False):
    if (folder/"SHA256SUMS").read_text()!=prior.manifest(folder,FILES):
        raise ValueError("Changed window resume archive")
    builds = read(folder/"builds.json")
    listings,optimized = [json.loads(gzip.decompress((folder/f).read_bytes())) for f in FILES[1:3]]
    check_build(builds,listings,optimized)
    paths = read(folder/"trace.json")
    trace.check(paths)
    if rebuilt and (prior.rebuild(HERE)!=(builds,listings) or paths!=trace.collect()):
        raise ValueError("Build, V8 listing or branch counts differ")
    if with_webkit:
        shared.check_webkit(builds,optimized,code.webkit(builds),variant="Prior")
    return shared.read_trials(folder,builds,optimized,TAGS,check_run)


def schedules(group,engine,key,study=b):
    for tag in study.LAYOUTS:
        for side in study.r.SIDES:
            raws = {p:shared.samples(group,p+"-"+tag,side,engine,key) for p in study.PANELS}
            windows = {p:shared.medians(raw) for p,raw in raws.items()}
            gap = max(abs(m["Slop B"]-m["Slop"]) for m in windows.values())
            zero = any(0 in values for raw in raws.values() for values in raw.values())
            yield tag,side,windows,gap,zero


def margins(windows,others):
    # Only compare medians from the same runtime. A negative margin
    # means that a peer was faster than its local Slop instance.
    return {n:m[n]-m["Slop"] for m in windows.values() for n in others if n in m}


def verdict(trials,others):
    outcomes = set()
    for _,_,windows,gap,zero in trials:
        delta = min(margins(windows,others).values())
        outcomes.add("uncertain" if zero else "tie" if delta==0 else "uncertain" if abs(delta)<=gap
                     else "lead" if delta>0 else "loss")
    return outcomes.pop() if len(outcomes)==1 and len(trials)==4 else "uncertain"


def comparisons(runs):
    for word,group in runs.items():
        for engine in b.ENGINES:
            for key in b.KEYS:
                trials = list(schedules(group,engine,key))
                scores = [margins(m,b.PEERS) for _,_,m,_,_ in trials]
                best = [n for n in b.PEERS if any(s[n]==min(s.values()) for s in scores)]
                yield [word,engine,key,*(verdict(trials,names) for names in FIELDS.values()),", ".join(best)]


def totals(rows):
    for label,keys in (("Prior eighteen",b.prev.KEYS),("Held out",("patches","salt")),("All",b.KEYS)):
        for col,field in enumerate(FIELDS,3):
            counts = Counter(row[col] for row in rows if row[2] in keys)
            yield [label,field,*(counts[k] for k in OUTCOMES)]


def schedules_table(group,engine,study=b):
    rows = []
    names = [name for values in study.PANELS.values() for name in values]
    for key in study.KEYS:
        for tag,side,m,gap,zero in schedules(group,engine,key,study):
            medians = [m[p][n] for p,keys in study.PANELS.items() for n in keys]
            rows.append([key,tag,side,*(f"{n:.3f}" for n in medians),f"{gap:.3f}","yes" if zero else ""])
    return table(["Input","Layout","Order",*names,"Gap","Zero"],rows)


def trace_table(paths):
    rows = [[w,k,n,*(f"{v:,}" for v in counts)]
            for w,group in paths.items() for k,data in group.items() for n,counts in data.items()]
    return table(["Width","Input","Build","Scans","With progress","Rows skipped","Individual rows"],rows)


def render(folder=ROOT,rebuilt=False,with_webkit=False):
    runs,builds,versions,optimized,elapsed = validate(folder,rebuilt,with_webkit)
    rows = list(comparisons(runs))
    return "\n\n".join([
        "## Results",
        table(["Patterns","Comparator","Leads","Ties","Uncertain","Losses"],totals(rows)),
        "The right column lists each program with the smallest margin against Slop in one or more "
        "schedules. A negative margin favors the peer. Rounded values can hide small differences.",
        table(["Width","Engine","Input",*FIELDS,"Smallest margins"],rows),
        "## Which rows ran individually",
        "Scans count entries into the rejection loop. A scan makes progress if it skips at least one "
        "complete block. Individual counts exclude accepted groups, rejections by the scalar AND test "
        "and the three final rows. Prior is d6efb84.",
        trace_table(read(folder/"trace.json")),
        "## Generated code",
        "Wasm bytes cover the module. V8 instruction bytes and WebKit disassembly lines cover the "
        "batch function. The last column compares the two normalized WebKit listings.",
        table(["Width","Program","Wasm bytes","V8 bytes","Open lines","Reserved lines","WebKit code"],
              shared.code_rows(builds,optimized,code.WEBKIT)),
        "## Run records",
        "Elapsed time includes startup, preparation and all checks. Timed seconds count recorded calls only. "
        "The [observer times](history/window-resume/elapsed.json) are relative to each run.",
        table(["Run","Rounds","Calls","Zeros","Elapsed s","Timed s","Host samples","Warnings"],
              shared.run_rows(runs,elapsed,ROOT.name)),
        "## Medians in milliseconds",
        "The first four times come from the compiler group and the next six come from the peer group. "
        "Slop B is the duplicate in that group. Gap is the larger difference between paired copies. "
        "Zero marks a zero-duration sample in either group.",
        *("### "+word+" on "+LABELS[e]+" "+versions[e]+"\n\n"+schedules_table(group,e)
          for word,group in runs.items() for e in b.ENGINES)])


def published():
    parts = (b.SRC/"window-resume.md").read_text().split(MARK)
    if len(parts)!=2 or parts[1]!=render()+"\n":
        raise ValueError("Changed window resume tables")
    check_sdk(read(ROOT/"builds.json"))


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
