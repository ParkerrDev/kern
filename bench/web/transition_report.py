"""Check and render the rolling transition study with separate path counts."""
import argparse
import gzip
import json
from pathlib import Path

from pair_report import read
from scan_report import table
import cursor_report as shared
import reject_report as prev
import window_listing as jsc
import window_report as prior
import transition_runs as b
import transition_trace as trace
from transition_runs import old,r

ROOT = b.SRC/"history/transitions"
MARK = "<!-- transition results -->\n\n"
TAGS = dict(probes=b.p,variants=b.v,retry=b.retry,first=b,second=b)
FILES = (*prev.FILES,"trace.json","elapsed.json")
HASHES = {s:dict(prev.HASHES[s],short=short,irregular=irregular) for s,short,irregular in
          (("i32",2303450087,3106946470),("i64",549474012,159255711))}
REJECTED = dict(prev.REJECTED,short=1098515,irregular=1049475)
FIELDS = {"f9a723f":["Prior"],"C groups":["C groups"],"C tagged":["C tagged"],
          "Previous peers":b.prev.PEERS,"All peers":b.PEERS}
GROUPS = (("First nine",b.prev.KEYS),("All eleven",b.KEYS))


def webkit(builds):
    return shared.webkit(builds,b)


# Two clean captures of C reset differed in the input order of one AND.
# Pin the complete normalized listings for each width, including both offsets.
RESET_ORDERS = {
    "i32":("b056e6dbe6adaee8e56c50b4a8689bcc5e28c5e1cfe8360aca4a4bef8a9423bb",
           "17e4e57d14e4bf21ad1c884342a9915ad8e5e4441216ea57330ce2cdf550a1f3"),
    "i64":("e862c778db5df5922997b2fb5a5004cf436eb26db2a85a81b1daafdcc4d6bc86",
           "16e5d7fb415c05393f6f36831dcd963370372a4bc9d2dfdef23213a4b8898605")}


def check_webkit(builds,expected,actual,programs=b.WEBKIT):
    for word,meta in builds.items():
        for name in programs:
            want,got = expected[word][name],actual[word][name]
            if want==got:
                continue
            jsc.check(want,meta["modules"][name])
            jsc.check(got,meta["modules"][name])
            if name!="C reset" or {want["digest"],got["digest"]}!=set(RESET_ORDERS[word]):
                raise ValueError(f"WebKit disassembly differs for {word} {name}")


def check_build(builds,code,optimized):
    shared.check_modules(builds,code,optimized,b,prev.ROOT,{"Prior":"Slop"},b.prev.PEERS)
    for word,meta in builds.items():
        modules = meta["modules"]
        actual,probe = modules["Slop"],modules["Tagged"]
        if actual["maps"]!=probe["maps"] or actual["bytes"]!=probe["bytes"]:
            raise ValueError("Selected probe instructions changed")
        # WABT moves the i32 custom section when rebuilding probes.
        if (actual["sha256"]==probe["sha256"])!=(word=="i64"):
            raise ValueError("Unexpected probe identity")
        distinct = len({m["sha256"] for m in modules.values()})
        if distinct!=len(b.PROGRAMS)-1-int(word=="i64"):
            raise ValueError("Unexpected duplicate binary")


def check_run(word,tag,data,meta,versions):
    study = TAGS[tag]
    engines = r.ENGINES if study is b else study.ENGINES
    prior.check_samples(word,study,engines,b.PEERS,data,meta,versions,HASHES[word],REJECTED)


def schedule_times(here=b.HERE,tags=TAGS):
    """Retain observer times relative to each run without unrelated process records."""
    times = {}
    for word in old.WIDTHS:
        times[word] = {}
        for tag in tags:
            host = read(here/word/tag/"host.json")
            origin = host["window"]["start_ns"]
            rows = []
            for i,trial in enumerate(host["trials"]):
                if (trial["group"],trial["case"],trial["block"],trial["completed"])!=("web",tag,i,True):
                    raise ValueError("Incomplete observer trial")
                rows.append([trial["start_ns"]-origin,trial["stop_ns"]-origin])
            times[word][tag] = rows
    return times


def durations(runs,times,tags=TAGS):
    """Join each observed window to its samples in execution order."""
    if tuple(times)!=tuple(runs) or any(tuple(t)!=tuple(tags) for t in times.values()):
        raise ValueError("Missing schedule times")
    for word,trials in runs.items():
        for tag,trial in trials.items():
            previous = 0
            schedules = [(side,e,t) for side,group in trial["engines"].items() for e,t in group.items()]
            for (side,engine,data),(start,end) in zip(schedules,times[word][tag],strict=True):
                if type(start)!=int or type(end)!=int or not previous<=start<end:
                    raise ValueError("Invalid schedule times")
                previous = end
                elapsed = (end-start)/1e9
                timed = sum(sum(g) for row in data["results"].values() for g in row["samples"].values())/1000
                if timed>elapsed:
                    raise ValueError("Timed calls exceed schedule duration")
                yield word,tag,side,engine,elapsed,timed


def schedule_table(runs,times,tags=TAGS):
    columns = ["Width","Run","Order","Engine","Elapsed seconds","Timed seconds"]
    return table(columns,[[w,t,s,shared.LABELS[e],f"{total:.2f}",f"{timed:.2f}"]
                          for w,t,s,e,total,timed in durations(runs,times,tags) if t in ("first","second")])


def archive(folder):
    counts = trace.collect()
    prior.archive(folder,here=b.HERE,tags=TAGS,files=prev.FILES,capture=webkit)
    (folder/"trace.json").write_text(json.dumps(counts,indent=2)+"\n")
    (folder/"elapsed.json").write_text(json.dumps(schedule_times(),indent=2)+"\n")
    (folder/"SHA256SUMS").write_text(prior.manifest(folder,FILES))


def validate(folder=ROOT,rebuilt=False,with_webkit=False):
    if (folder/"SHA256SUMS").read_text()!=prior.manifest(folder,FILES):
        raise ValueError("Changed transition archive")
    builds = read(folder/"builds.json")
    code,optimized = [json.loads(gzip.decompress((folder/f).read_bytes())) for f in FILES[1:3]]
    check_build(builds,code,optimized)
    counts = read(folder/"trace.json")
    trace.check(counts)
    if rebuilt and (prior.rebuild(b.HERE)!=(builds,code) or trace.collect()!=counts):
        raise ValueError("Rebuilt programs or path counts differ")
    if with_webkit:
        check_webkit(builds,optimized,webkit(builds))
    runs,versions = prior.read_runs(folder,builds,TAGS,check_run)
    list(durations(runs,read(folder/"elapsed.json")))
    return runs,builds,versions,optimized


def comparisons(runs):
    return shared.comparisons(runs,b,FIELDS)


def path_table(counts):
    columns = ["Input","Program","16-row boundary","1,024-row boundary","Individually checked rows"]
    return table(columns,[[key,name,*(f"{n:,}" for n in row)] for key,cases in counts["i32"].items()
                          for name,row in cases.items()])


def render(folder=ROOT,rebuilt=False,with_webkit=False):
    results = validate(folder,rebuilt,with_webkit)
    rows = list(comparisons(results[0]))
    summary = list(shared.totals(rows,GROUPS,FIELDS))
    return "\n\n".join([path_table(read(folder/"trace.json")),
                       "## Time in the full schedules",
                       "Elapsed time includes startup, preparation, warmup, checks and shutdown. "
                       "Timed seconds sum the individual calls used for scoring. "
                       "The [observer times](history/transitions/elapsed.json) are in nanoseconds "
                       "from the start of each run, in execution order.",
                       schedule_table(results[0],read(folder/"elapsed.json")),
                       shared.tables(results,rows,summary,FIELDS,TAGS,ROOT.name)])


def published():
    parts = (b.SRC/"transitions.md").read_text().split(MARK)
    if len(parts)!=2 or parts[1]!=render()+"\n":
        raise ValueError("Changed transition tables")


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
