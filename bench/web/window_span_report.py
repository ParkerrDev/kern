"""Validate and render timing, path and machine code evidence for rolling windows."""
import argparse
import gzip
import json
from math import isfinite
from functools import partial
from pathlib import Path
from types import SimpleNamespace

from pair_report import read
from scan_report import table
import cursor_report as shared
import transition_report as prev
import window_report as prior
import window_span_runs as b
import window_span_trace as trace
from window_span_runs import old,r

ROOT = b.SRC/"history/window-spans"
MARK = "<!-- window span results -->\n\n"
TAGS = dict(probes=b.p,variants=b.v,retry=b.retry,recovery=b.recovery,packed=b.packed,
            bands=b.bands,tags=b.tags,first=b,second=b)
RAW = ("builds.json","code.json.gz","webkit.json.gz",*(f"{s}-{t}.json" for s in old.WIDTHS for t in TAGS))
FILES = (*RAW,"trace.json","elapsed.json")
HASHES = {
    "i32":dict(prev.HASHES["i32"],islands=3522104283,switch=364795211,bands=4026046522,drift=1019759545),
    "i64":dict(prev.HASHES["i64"],islands=4280476276,switch=541155259,bands=4104492679,drift=3234044909)}
REJECTED = dict(prev.REJECTED,islands=6145,switch=1064822,bands=98025,drift=258616)
FIELDS = {"1500da4":["Prior"],"Zig":["Zig"],"C recent":["C recent"],
          "Previous peers":b.prev.PEERS,"All peers":b.PEERS}
GROUPS = (("First eleven",b.prev.KEYS),("All fifteen",b.KEYS))


# These were the same two experiments before their filenames changed to
# avoid a collision with an older study. Keep their original fingerprints.
SETUP = tuple(f"{s}-{t}.json" for s in old.WIDTHS for t in ("probes","variants"))


def setup_sources(study):
    sources = study.sources()
    for name in ("span_probes","span_variants"):
        path = b.SRC/("window_"+name+".py")
        if str(path) in sources:
            del sources[str(path)]
            original = path.read_bytes().replace(b"window_span_",b"span_").replace(b'"window-spans"',b'"spans"')
            sources[str(b.SRC/(name+".py"))] = b.identity(original)
    return sources


INTERRUPTED = "i64-first-interrupted.txt"


def check_interrupted(text):
    # The run stopped after three engines. Only rounded medians survived.
    header,*rows = text.splitlines()
    if header!=" ".join(b.NAMES):
        raise ValueError("Changed partial results header")
    cases = ((e,k) for e in ("node","chromium","firefox") for k in b.KEYS)
    for line,(engine,key) in zip(rows,cases,strict=True):
        order,name,case,*values = line.split()
        if ((order,name,case)!=("forward",engine,key) or len(values)!=len(b.NAMES)
                or any(not isfinite(float(n)) or float(n)<0 for n in values)):
            raise ValueError("Invalid interrupted schedule")


def check_setup(builds,versions):
    folder = ROOT/"setup"
    if (folder/"SHA256SUMS").read_text()!=prior.manifest(folder,(*SETUP,INTERRUPTED)):
        raise ValueError("Changed preliminary runs")
    check_interrupted((folder/INTERRUPTED).read_text())
    for word,meta in builds.items():
        for tag in ("probes","variants"):
            data = read(folder/f"{word}-{tag}.json")
            study = TAGS[tag]
            original = SimpleNamespace(NAMES=study.NAMES,KEYS=study.KEYS,
                                       sources=partial(setup_sources,study))
            prior.check_samples(word,original,study.ENGINES,b.PEERS,data,meta,versions,HASHES[word],REJECTED)


def webkit(builds):
    return shared.webkit(builds,b)


def check_build(builds,code,optimized):
    shared.check_modules(builds,code,optimized,b,prev.ROOT,{"Prior":"Slop"},b.prev.PEERS)
    for word,meta in builds.items():
        modules = meta["modules"]
        actual,probe = modules["Slop"],modules["High"]
        if actual["maps"]!=probe["maps"] or actual["bytes"]!=probe["bytes"]:
            raise ValueError("Selected probe instructions changed")
        if (actual["sha256"]==probe["sha256"])!=(word=="i64"):
            raise ValueError("Unexpected custom section order")
        distinct = len({m["sha256"] for m in modules.values()})
        if distinct!=len(b.PROGRAMS)-1-int(word=="i64"):
            raise ValueError("Unexpected duplicate binary")


def check_run(word,tag,data,meta,versions):
    study = TAGS[tag]
    engines = r.ENGINES if study is b else study.ENGINES
    prior.check_samples(word,study,engines,b.PEERS,data,meta,versions,HASHES[word],REJECTED)


def check_paths(counts):
    trace.check(counts)
    previous = read(prev.ROOT/"trace.json")
    for word,group in previous.items():
        for key,row in group.items():
            short,long,checked = row["Slop"]
            if counts[word][key]["Prior"]!=[short,0,long,0,checked]:
                raise ValueError("Prior took different branches")


def archive(folder):
    counts = trace.collect()
    prior.archive(folder,here=b.HERE,tags=TAGS,files=RAW,capture=webkit)
    (folder/"trace.json").write_text(json.dumps(counts,indent=2)+"\n")
    (folder/"elapsed.json").write_text(json.dumps(prev.schedule_times(b.HERE,TAGS),indent=2)+"\n")
    (folder/"SHA256SUMS").write_text(prior.manifest(folder,FILES))


def validate(folder=ROOT,rebuilt=False,with_webkit=False):
    if (folder/"SHA256SUMS").read_text()!=prior.manifest(folder,FILES):
        raise ValueError("Changed window span archive")
    builds = read(folder/"builds.json")
    code,optimized = [json.loads(gzip.decompress((folder/f).read_bytes())) for f in FILES[1:3]]
    check_build(builds,code,optimized)
    counts = read(folder/"trace.json")
    check_paths(counts)
    if rebuilt and (prior.rebuild(b.HERE)!=(builds,code) or trace.collect()!=counts):
        raise ValueError("Rebuilt programs or path counts differ")
    if with_webkit:
        prev.check_webkit(builds,optimized,webkit(builds),b.WEBKIT)
    runs,versions = prior.read_runs(folder,builds,TAGS,check_run)
    if folder==ROOT:
        check_setup(builds,versions)
    list(prev.durations(runs,read(folder/"elapsed.json"),TAGS))
    return runs,builds,versions,optimized


def comparisons(runs):
    return shared.comparisons(runs,b,FIELDS)


def path_table(counts):
    columns = ["Input","Program","16 rows","256 rows","1,024 rows","2,048 rows","Individually checked rows"]
    return table(columns,[[key,name,*(f"{n:,}" for n in row)] for key,cases in counts["i32"].items()
                          for name,row in cases.items()])


def render(folder=ROOT,rebuilt=False,with_webkit=False):
    results = validate(folder,rebuilt,with_webkit)
    rows = list(comparisons(results[0]))
    summary = list(shared.totals(rows,GROUPS,FIELDS))
    return "\n\n".join([path_table(read(folder/"trace.json")),
                       "## Time in the full schedules",
                       "Elapsed seconds include startup, preparation, checks and shutdown. Timed seconds "
                       "sum the prepared calls. The [observer times](history/window-spans/elapsed.json) "
                       "are in nanoseconds since the start of each run, in execution order.",
                       prev.schedule_table(results[0],read(folder/"elapsed.json"),TAGS),
                       shared.tables(results,rows,summary,FIELDS,TAGS,ROOT.name)])


def published():
    parts = (b.SRC/"window-spans.md").read_text().split(MARK)
    if len(parts)!=2 or parts[1]!=render()+"\n":
        raise ValueError("Changed window span tables")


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
