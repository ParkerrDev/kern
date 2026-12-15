"""Replay checked rolling batches, including the allocation controls and rejected probes."""
import argparse
from collections import Counter
from functools import partial
import gzip
import json
from pathlib import Path
from statistics import median
from types import SimpleNamespace

from byte_report import OUTCOMES
from filter_report import LABELS
from hashlib import sha256
from pair_report import read,check_listings
from scan_report import table
import transition_report as timing
import window_report as prior
import window_span_report as prev
import window_order_code as code
from window_order_code import b,o,r,old,jsc,HERE

ROOT = b.SRC/"history/window-order"
MARK = "<!-- window order results -->\n\n"
PANELS = {p+"-"+tag:(names,n) for tag,n in b.LAYOUTS.items() for p,names in b.PANELS.items()}
TAGS = {w:(*o.LAYOUTS,*code.PROBES,*PANELS) if w=="i64" else (*code.PROBES,*PANELS) for w in old.WIDTHS}
FILES = ("builds.json","code.json.gz","webkit.json.gz","elapsed.json",
         *(w+"-"+tag+".json" for w,orders in TAGS.items() for tag in orders))
HASHES = {w:dict(prev.HASHES[w],mixedHigh=prev.HASHES[w]["invalid"],rotate=prev.HASHES[w]["invalid"],
                 gaps=n) for w,n in (("i32",3578764654),("i64",1153575782))}
REJECTED = dict(prev.REJECTED,mixedHigh=old.ROWS,rotate=old.ROWS,gaps=2093034)
FIELDS = {"Scalar":("Slop",),"C lanes":("C lanes",),"Fastest peer":b.PEERS}


def archive(folder,here=HERE,schedules=TAGS,files=FILES,capture=code.webkit):
    builds,listings = prior.rebuild(here)
    optimized = capture(builds)
    times = {}
    for word,tags in schedules.items():
        times[word] = {}
        for tag in tags:
            host = read(here/word/tag/"host.json")
            start = host["window"]["start_ns"]
            rows = host["trials"]
            for i,row in enumerate(rows):
                if (row["group"],row["case"],row["block"],row["completed"])!=("web",tag,i,True):
                    raise ValueError("Incomplete observer trial")
            times[word][tag] = [[t["start_ns"]-start,t["stop_ns"]-start] for t in rows]
    folder.mkdir(parents=True)
    for name,data in (("builds",builds),("elapsed",times)):
        (folder/(name+".json")).write_text(json.dumps(data,indent=2)+"\n")
    for name,data in (("code",listings),("webkit",optimized)):
        raw = json.dumps(data,separators=(",",":")).encode()
        (folder/(name+".json.gz")).write_bytes(gzip.compress(raw,mtime=0))
    for word,tags in schedules.items():
        for tag in tags:
            (folder/f"{word}-{tag}.json").write_bytes((here/word/tag/"runs.json").read_bytes())
    (folder/"SHA256SUMS").write_text(prior.manifest(folder,files))


def check_build(builds,listings,optimized):
    history = read(o.ARCHIVE/"builds.json")
    if tuple(builds)!=tuple(old.WIDTHS) or tuple(optimized)!=tuple(builds):
        raise ValueError("Missing widths")
    for word,meta in builds.items():
        modules = meta["modules"]
        if (meta["previous"]!=o.BASE or meta["sources"]!=b.sources(0) or meta["rust"]!={}
                or meta["versions"]!=history[word]["versions"] or meta["machine"]!="x86_64"
                or tuple(modules)!=code.PROGRAMS or tuple(optimized[word])!=tuple(b.LAYOUTS)
                or meta["generated"]!=b.identity(b.source(word).encode())):
            raise ValueError("Changed source, program or toolchain")
        for name in ("Slop",*o.PEERS):
            if modules[name]!=history[word]["modules"][name]:
                raise ValueError("Historical control changed")
        vector,probe = modules["Vector"],modules["More"]
        if (vector["maps"]!=probe["maps"] or vector["bytes"]!=probe["bytes"]
                or (vector==probe)!=(word=="i64") or vector["maps"]["batch"]["vectors"]!=4
                or len({m["sha256"] for m in modules.values()})!=len(modules)-int(word=="i64")):
            raise ValueError("Different selection or duplicate")
        for name,module in modules.items():
            fn = module["maps"]["batch"]
            if (fn["export"]!=b.w.symbols(name,{})["batch"] or fn["wat"]["bytes"]<=0
                    or module["bytes"]<=0 or bool(fn["vectors"])!=(name not in (*o.PEERS,"Slop","Carry","Swap","Split"))):
                raise ValueError("Wrong batch function")
        for group in optimized[word].values():
            if tuple(group)!=code.WEBKIT:
                raise ValueError("Missing optimized function")
            for name,data in group.items():
                jsc.check(data,modules[name])
    check_listings({(w,n):m for w,meta in builds.items() for n,m in meta["modules"].items()},listings)


def check_sdk(builds):
    # The active SDK now uses a different vector loop. Keep the exact
    # archive identity and module set that supplied these four binaries.
    path = ROOT.parent/"d6efb84/footprint.json"
    if sha256(path.read_bytes()).hexdigest()!="e490b7bf4ed7a6e4046bada2acde2992fb3618fa64e7b3d9e60026bc416b355f":
        raise ValueError("Changed d6efb84 SDK record")
    current = read(path)["current"]["modules"]
    for word,meta in builds.items():
        stem = "rolling-batch"+("-i64" if word=="i64" else "")+"-opt"
        for name,suffix in (("Slop",".wasm"),("Vector","-simd.wasm")):
            if meta["modules"][name]["sha256"]!=current[stem+suffix]["sha256"]:
                raise ValueError("SDK rolling module differs from timed binary")


def check_run(word,tag,data,meta,versions):
    if tag in PANELS:
        names,n = PANELS[tag]
        study = SimpleNamespace(NAMES=names,KEYS=b.KEYS,sources=partial(b.sources,n))
        engines = o.ENGINES
    elif tag in o.LAYOUTS:
        n = o.LAYOUTS[tag]
        study = SimpleNamespace(NAMES=o.NAMES,KEYS=o.KEYS,sources=partial(o.sources,n))
        engines = o.ENGINES
    else:
        study = code.PROBES[tag]
        n,engines = 0,study.ENGINES
    prior.check_samples(word,study,engines,b.PEERS,data,meta,versions,HASHES[word],REJECTED)
    if any(t["pages"]!=[1]*n for group in data["engines"].values() for t in group.values()):
        raise ValueError("Changed memory allocation")


def check_webkit(builds,saved,fresh,variant="Vector"):
    # Repeated captures commuted register-only TEST operands. Both are
    # read, neither is written, and their AND sets identical flags.
    exchanges = {("i32","open",variant):("47c test %r13d, %edx","47c test %edx, %r13d")}
    if variant=="Prior":
        exchanges["i64","reserved",variant] = "51a test %r10d, %r11d","51a test %r11d, %r10d"
    for word,layouts in saved.items():
        for tag,group in layouts.items():
            for name,want in group.items():
                got = fresh[word][tag][name]
                if want==got:
                    continue
                jsc.check(got,builds[word]["modules"][name])
                key = word,tag,name
                if key not in exchanges:
                    raise ValueError(f"WebKit disassembly differs for {word} {tag} {name}")
                before,after = exchanges[key]
                if after in want["lines"]:
                    before,after = after,before
                lines = [after if line==before else line for line in want["lines"]]
                if want["lines"].count(before)!=1 or got!=dict(want,lines=lines,digest=jsc.digest(lines)):
                    raise ValueError(f"WebKit disassembly differs for {word} {tag} {name}")


def validate(folder=ROOT,rebuilt=False,with_webkit=False):
    if (folder/"SHA256SUMS").read_text()!=prior.manifest(folder,FILES):
        raise ValueError("Changed window order archive")
    builds = read(folder/"builds.json")
    listings,optimized = [json.loads(gzip.decompress((folder/f).read_bytes())) for f in FILES[1:3]]
    check_build(builds,listings,optimized)
    if rebuilt and prior.rebuild(HERE)!=(builds,listings):
        raise ValueError("Build or V8 listing differs")
    if with_webkit:
        check_webkit(builds,optimized,code.webkit(builds))
    return read_trials(folder,builds,optimized,TAGS,check_run)


def read_trials(folder,builds,optimized,schedules,check):
    times = read(folder/"elapsed.json")
    runs,versions,cpus,elapsed = {},{},set(),[]
    if tuple(times)!=tuple(schedules):
        raise ValueError("Missing schedule times")
    for word,tags in schedules.items():
        runs[word] = {}
        for tag in tags:
            data = read(folder/f"{word}-{tag}.json")
            check(word,tag,data,builds[word],versions)
            cpus.update(data["affinity"])
            runs[word][tag] = data
        elapsed.extend(timing.durations({word:runs[word]},{word:times[word]},tags))
    if len(cpus)!=1 or versions["node"]!=builds["i32"]["versions"]["node"]:
        raise ValueError("Different CPU or runtime")
    return runs,builds,versions,optimized,elapsed


def samples(group,tag,side,engine,key):
    return group[tag]["engines"][side][engine]["results"][key]["samples"]


def medians(row):
    return {name:median(values) for name,values in row.items()}


def schedules(group,engine,key):
    for tag in b.LAYOUTS:
        for side in r.SIDES:
            raws = {p:samples(group,p+"-"+tag,side,engine,key) for p in b.PANELS}
            windows = {p:medians(raw) for p,raw in raws.items()}
            gap = max(abs(m[name[:-2]]-t) for m in windows.values()
                      for name,t in m.items() if name.endswith(" B"))
            zero = any(0 in values for raw in raws.values() for values in raw.values())
            yield tag,side,windows,gap,zero


def verdict(trials,others):
    results = set()
    for _,_,windows,gap,zero in trials:
        m = windows["compiler" if "Slop" in others else "peers"]
        delta = min(m[n] for n in others)-m["Vector"]
        results.add("uncertain" if zero else "tie" if delta==0 else "uncertain" if abs(delta)<=gap
                    else "lead" if delta>0 else "loss")
    return results.pop() if len(results)==1 and len(trials)==4 else "uncertain"


def comparisons(runs):
    for word,group in runs.items():
        for engine in o.ENGINES:
            for key in b.KEYS:
                trials = list(schedules(group,engine,key))
                winners = [n for n in b.PEERS if any(m["peers"][n]==min(m["peers"][p] for p in b.PEERS)
                                                    for _,_,m,_,_ in trials)]
                yield [word,engine,key,*(verdict(trials,names) for names in FIELDS.values()),", ".join(winners)]


def totals(rows):
    for name,keys in (("Prior fifteen",b.span.KEYS),("Two held out",("rotate","gaps")),("All",b.KEYS)):
        for col,field in enumerate(FIELDS,3):
            counts = Counter(row[col] for row in rows if row[2] in keys)
            yield [name,field,*(counts[k] for k in OUTCOMES)]


def code_rows(builds,optimized,programs=code.WEBKIT):
    for word,meta in builds.items():
        for name in programs:
            module = meta["modules"][name]
            fn = module["maps"]["batch"]
            first,last = [optimized[word][t][name] for t in b.LAYOUTS]
            yield [word,name,module["bytes"],fn["instructions"],len(first["lines"]),len(last["lines"]),
                   "same" if first==last else "different"]


def allocation_rows(runs):
    for tag,count in o.LAYOUTS.items():
        for side in r.SIDES:
            raw = samples(runs["i64"],tag,side,"webkit","short")
            yield [tag,count,side,*(f"{median(raw[n]):g}" for n in o.NAMES)]


def schedules_table(group,engine):
    def fmt(value):
        return f"{value:.3f}"
    rows = []
    for key in b.KEYS:
        for tag,side,m,gap,zero in schedules(group,engine,key):
            rows.append([key,tag,side,*(fmt(m[p][n]) for p,names in b.PANELS.items() for n in names),
                         fmt(gap),"yes" if zero else ""])
    return table(["Input","Layout","Order",*b.PANELS["compiler"],"Peer run",*b.PEERS,"Peer copy",
                  "Gap","Zero"],rows)


def counts(trial):
    rounds = calls = zeros = 0
    for group in trial["engines"].values():
        for data in group.values():
            for row in data["results"].values():
                samples = row["samples"]
                rounds += len(next(iter(samples.values())))
                calls += sum(len(s) for s in samples.values())
                zeros += sum(s.count(0) for s in samples.values())
    return rounds,calls,zeros


def run_rows(runs,elapsed,study="window-order"):
    for word,group in runs.items():
        for tag,trial in group.items():
            host = trial["conditions"]
            name = f"{word}-{tag}.json"
            durations = [row[-2:] for row in elapsed if row[:2]==(word,tag)]
            seconds = [f"{sum(col):.3f}" for col in zip(*durations)]
            yield [f"[{name}](history/{study}/{name})",*counts(trial),*seconds,host["samples"],
                   ", ".join(host["risks"]) or "none"]


def render(folder=ROOT,rebuilt=False,with_webkit=False):
    runs,builds,versions,optimized,elapsed = validate(folder,rebuilt,with_webkit)
    rows = list(comparisons(runs))
    return "\n\n".join([
        "## Results",
        table(["Patterns","Comparator","Leads","Ties","Uncertain","Losses"],totals(rows)),
        "The fastest peer can change by schedule. The right column lists every peer that reached "
        "the lowest median in at least one of the four schedules, including ties.",
        table(["Width","Engine","Input",*FIELDS,"Fastest names"],rows),
        "## Allocation check",
        "WebKit medians in milliseconds on i64 Short. Held memories stay live through the last check.",
        table(["Run","Held","Order",*o.NAMES],allocation_rows(runs)),
        "## Compiled loops",
        "Wasm bytes cover the module. V8 instruction bytes and WebKit disassembly lines cover the "
        "batch function. The final column compares normalized WebKit listings for zero and eight reservations.",
        table(["Width","Program","Wasm bytes","V8 bytes","Open lines","Reserved lines","WebKit code"],
              code_rows(builds,optimized)),
        "## Run records",
        "Elapsed seconds include browser startup, input generation and checks. Timed seconds sum only "
        "the recorded calls. The [observer times](history/window-order/elapsed.json) are relative to each run.",
        table(["Run","Rounds","Calls","Zeros","Elapsed s","Timed s","Host samples","Warnings"],
              run_rows(runs,elapsed)),
        "## Medians in milliseconds",
        "Each row shows both runs. Vector and Slop are SIMD and scalar Slop. Peer run and Peer copy "
        "are the two SIMD instances in the comparison with C and Zig. Gap is the largest difference "
        "between paired copies. Zero flags a zero-duration sample in either run. Decisions use full precision.",
        *("### "+word+" on "+LABELS[e]+" "+versions[e]+"\n\n"+schedules_table(group,e)
          for word,group in runs.items() for e in o.ENGINES)])


def published():
    parts = (b.SRC/"window-order.md").read_text().split(MARK)
    if len(parts)!=2 or parts[1]!=render()+"\n":
        raise ValueError("Changed window order tables")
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
