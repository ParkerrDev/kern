"""Replay and score the byte-cursor experiment and its unscored probes."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from byte_report import verdict,OUTCOMES
from filter_report import LABELS,windows
from pair_report import read,check_listings
from scan_report import table
import window_listing as jsc
import window_report as prior
import cursor_runs as b
from cursor_runs import p,v,retry,old,r,w

ROOT = b.SRC/"history/cursor"
MARK = "<!-- cursor results -->\n\n"
TAGS = dict(probes=p,variants=v,retry=retry,first=b,second=b)
FILES = ("builds.json","code.json.gz","webkit.json.gz",*(f"{s}-{t}.json" for s in old.WIDTHS for t in TAGS))
HASHES = {s:dict(prior.HASHES[s],pulse=burst,sparse=rare) for s,burst,rare in
          (("i32",2237598105,1256069217),("i64",3764056560,1371801818))}
REJECTED = dict(prior.REJECTED,pulse=3073,sparse=131095)
FIELDS = {"ada4f07":["Prior"],"2932f27":["Grouped"],"C select":["C select"],
          "Previous peers":w.PEERS,"All peers":b.PEERS}


def webkit(builds,builder=b):
    return {s:{n:jsc.listing(builder.HERE/s/(n+".webkit.asm"),meta["modules"][n]) for n in builder.WEBKIT}
            for s,meta in builds.items()}


def check_build(builds,code,optimized):
    baselines = {"Prior":"Slop","Grouped":"Prior"}
    check_modules(builds,code,optimized,b,prior.ROOT,baselines,w.PEERS)
    for meta in builds.values():
        if len({m["sha256"] for m in meta["modules"].values()})!=len(b.PROGRAMS)-1:
            raise ValueError("Expected only the original Clang pair to match")


def check_modules(builds,code,optimized,builder,archive,baselines,peers):
    archived = read(archive/"builds.json")
    if tuple(builds)!=tuple(old.WIDTHS) or tuple(optimized)!=tuple(builds):
        raise ValueError("Missing builds")
    for word,meta in builds.items():
        ref = archived[word]
        modules = meta["modules"]
        if (meta["previous"]!=builder.p.BASE or meta["sources"]!=builder.sources()
                or meta["versions"]!=ref["versions"] or meta["machine"]!="x86_64"
                or tuple(modules)!=builder.PROGRAMS or meta["rust"]!=ref["rust"]
                or builder.identity(builder.source(word).encode())!=meta["generated"]):
            raise ValueError("Different build inputs")
        for key in (*baselines,*peers):
            label = baselines.get(key,key)
            if modules[key]!=ref["modules"][label]:
                raise ValueError("Changed historical module or machine code")
        for name,module in modules.items():
            fn = module["maps"]["batch"]
            if (fn["export"]!=w.symbols(name,meta["rust"])["batch"] or fn["vectors"]
                    or fn["wat"]["bytes"]<=0 or module["bytes"]<=0):
                raise ValueError("Wrong batch function")
        if tuple(optimized[word])!=builder.WEBKIT:
            raise ValueError("Missing WebKit code")
        for name,data in optimized[word].items():
            jsc.check(data,modules[name])
    check_listings({(s,n):m for s,meta in builds.items() for n,m in meta["modules"].items()},code)


def check_run(word,tag,data,meta,versions):
    study = TAGS[tag]
    engines = r.ENGINES if study is b else study.ENGINES
    prior.check_samples(word,study,engines,b.PEERS,data,meta,versions,HASHES[word],REJECTED)


def validate(folder=ROOT,rebuilt=False,with_webkit=False):
    if (folder/"SHA256SUMS").read_text()!=prior.manifest(folder,FILES):
        raise ValueError("Changed cursor archive")
    builds = read(folder/"builds.json")
    code,optimized = [json.loads(gzip.decompress((folder/f).read_bytes())) for f in FILES[1:3]]
    check_build(builds,code,optimized)
    if rebuilt and prior.rebuild(b.HERE)!=(builds,code):
        raise ValueError("Rebuild differs")
    if with_webkit and webkit(builds)!=optimized:
        raise ValueError("WebKit disassembly differs")
    runs,versions = prior.read_runs(folder,builds,TAGS,check_run)
    return runs,builds,versions,optimized


def comparisons(runs,builder=b,fields=FIELDS):
    for word,group in runs.items():
        trials = [group["first"],group["second"]]
        for engine,label in LABELS.items():
            for key in builder.KEYS:
                medians = list(windows(trials,engine,key))
                best = {n for m in medians for n in builder.PEERS if m[n]==min(m[k] for k in builder.PEERS)}
                zeros = sum(v.count(0) for t in trials for side in t["engines"].values()
                            for v in side[engine]["results"][key]["samples"].values())
                scores = ["uncertain" if zeros else verdict(medians,names,builder) for names in fields.values()]
                yield [word,label,key,*scores,", ".join(sorted(best)),zeros]


def totals(rows,groups=(("First five",w.KEYS),("All seven",b.KEYS)),fields=FIELDS):
    for label,keys in groups:
        for i,field in enumerate(fields,3):
            counts = Counter(row[i] for row in rows if row[2] in keys)
            yield [label,field,*(counts[k] for k in OUTCOMES)]


def render(folder=ROOT,rebuilt=False,with_webkit=False):
    runs,builds,versions,optimized = validate(folder,rebuilt,with_webkit)
    rows = list(comparisons(runs))
    return tables((runs,builds,versions,optimized),rows,list(totals(rows)),FIELDS,TAGS,ROOT.name)


def tables(results,rows,summary,fields,tags,name):
    runs,builds,versions,optimized = results
    # Each instance occupies each position once. Keep the spelling of archived tables.
    labels = {8:"eight",14:"fourteen",16:"sixteen",18:"eighteen"}
    probes,final = (len(tags[tag].NAMES) for tag in ("probes","first"))
    parts = [f"## Results across {len(rows)} cases",
             table(["Inputs","Slop against","Leads","Ties","Uncertain","Losses"],summary),
             table(["Width","Engine","Input",*fields,"Fastest peer at least once","Zero samples"],rows),
             "## Module size and generated instructions",
             "Wasm gives the module size in bytes. V8 gives optimized instruction bytes in the batch "
             "function. WebKit counts conditional moves across that function. Empty cells indicate "
             "that no WebKit listing was collected.",
             table(["Program","i32 Wasm","i32 V8","i32 WebKit","i64 Wasm","i64 V8","i64 WebKit"],
                   prior.code_rows(builds,optimized)),
             "## Recorded conditions",
             ", ".join(LABELS[e]+" "+versions[e] for e in r.ENGINES)+". "
             "The raw files include monitoring gaps. No external acceptance test ran.",
             table(["Raw samples","CPU","Observations","Flags"],
                   [[f"[{s} {tag}](history/{name}/{s}-{tag}.json)",d["affinity"][0],
                     d["conditions"]["samples"],", ".join(d["conditions"]["risks"]) or "None recorded"]
                    for s,group in runs.items() for tag,d in group.items()]),
             "## Median milliseconds per prepared call",
             f"Each cell summarizes {labels.get(probes,probes)} exploratory or "
             f"{labels.get(final,final)} final samples. B marks a second instance "
             "of the same module. Clang emitted identical modules for the original C and C++ loops."]
    return "\n\n".join(parts+prior.sample_tables(runs,tags))


def published():
    parts = (b.SRC/"cursor.md").read_text().split(MARK)
    if len(parts)!=2 or parts[1]!=render()+"\n":
        raise ValueError("Changed cursor tables")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input",type=Path,default=ROOT)
    cli.add_argument("--archive",action="store_true")
    cli.add_argument("--rebuilt",action="store_true")
    cli.add_argument("--webkit",action="store_true")
    args = cli.parse_args()
    if args.archive:
        prior.archive(args.input,here=b.HERE,tags=TAGS,files=FILES,capture=webkit)
    print(render(args.input,args.rebuilt,args.webkit))
