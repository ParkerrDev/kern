"""Check the archived sparse update study and reproduce its comparison tables."""
import argparse
from collections import Counter
from functools import partial
import gzip
import json
from pathlib import Path

from byte_report import OUTCOMES
from filter_report import LABELS
from hashlib import sha256
from pair_report import read
from scan_report import table
import window_order_report as shared
import window_report as prior
import window_resume_report as prev
import window_sparse_code as code
import window_sparse_trace as trace
from window_retry import old,BASE,HERE
from window_sparse_code import b

ROOT = b.SRC/"history/window-sparse"
MARK = "<!-- window sparse results -->\n\n"
PANELS = {p+"-"+tag:(names,n) for tag,n in b.LAYOUTS.items() for p,names in b.PANELS.items()}
TAGS = {word:(*code.PROBES,*PANELS) for word in old.WIDTHS}
RAW = ("builds.json","code.json.gz","webkit.json.gz","elapsed.json",
       *(w+"-"+tag+".json" for w,tags in TAGS.items() for tag in tags))
FILES = (*RAW,"trace.json")
HASHES = {"i32":dict(prev.HASHES["i32"],spray=3457398550,rare=3334893561,twins=1733407547),
          "i64":dict(prev.HASHES["i64"],spray=2271090730,rare=3015861956,twins=1698735176)}
REJECTED = dict(prev.REJECTED,spray=1966060,rare=2089007,twins=2064933)
FIELDS = {"4cceb52":("Prior",),"C sparse":("C sparse",),"Previous five":b.prev.PEERS,"All six":b.PEERS}
schedules = partial(prev.schedules,study=b)


def archive(folder):
    paths = trace.collect()
    shared.archive(folder,HERE,TAGS,RAW,code.webkit)
    (folder/"trace.json").write_text(json.dumps(paths,indent=2)+"\n")
    (folder/"SHA256SUMS").write_text(prior.manifest(folder,FILES))


def check_build(builds,listings,optimized):
    pairs = dict.fromkeys(("Prior","Always","Single","Next","Brief"),2)
    counts = {w:{**pairs,"Wide":8,"C sparse":5 if w=="i32" else 6} for w in old.WIDTHS}
    prev.check_programs(builds,listings,optimized,code,"Slop","Outer",counts)


def check_sdk(builds):
    path = ROOT.parent/"173575b/footprint.json"
    if sha256(path.read_bytes()).hexdigest()!="cd70a13b13c83055918fc1f34247333c6217a71dec4307f5be78b017e34bb1a0":
        raise ValueError("Changed 173575b SDK record")
    prev.check_modules(builds,read(path)["current"]["modules"],BASE)


def check_run(word,tag,data,meta,versions):
    prev.check_trial(word,tag,data,meta,versions,code,PANELS,HASHES,REJECTED)


def validate(folder=ROOT,rebuilt=False,with_webkit=False):
    if (folder/"SHA256SUMS").read_text()!=prior.manifest(folder,FILES):
        raise ValueError("Changed sparse window archive")
    builds = read(folder/"builds.json")
    listings,optimized = [json.loads(gzip.decompress((folder/f).read_bytes())) for f in FILES[1:3]]
    check_build(builds,listings,optimized)
    paths = read(folder/"trace.json")
    trace.check(paths,REJECTED)
    if rebuilt and (prior.rebuild(HERE)!=(builds,listings) or paths!=trace.collect()):
        raise ValueError("Build, V8 listing or path counts differ")
    if with_webkit and code.webkit(builds)!=optimized:
        raise ValueError("WebKit disassembly differs")
    return shared.read_trials(folder,builds,optimized,TAGS,check_run)


def raw_verdict(trials,others):
    if others!=("Prior",):
        return prev.verdict(trials,others)
    # Prior is present in both groups. Require agreement in both instead
    # of overwriting one group's comparison or pooling their medians.
    outcomes = set()
    for panel in b.PANELS:
        local = [(tag,side,{panel:m[panel]},gap,zero) for tag,side,m,gap,zero in trials]
        outcomes.add(prev.verdict(local,others))
    return outcomes.pop() if len(outcomes)==1 else "uncertain"


def verdict(trials,others,resolve=raw_verdict):
    # The median of six integer nanosecond durations can fall on a half
    # nanosecond. Tiny remainders from timestamp subtraction must not
    # turn a margin equal to the duplicate gap into a lead or a loss.
    original = resolve(trials,others)
    if original not in ("lead","loss"):
        return original
    rounded = []
    for layout,side,groups,gap,zero in trials:
        ticks = {panel:{n:round(t*2_000_000) for n,t in m.items()} for panel,m in groups.items()}
        rounded.append((layout,side,ticks,round(gap*2_000_000),zero))
    return original if resolve(rounded,others)==original else "uncertain"


def comparisons(runs,score=verdict):
    for word,group in runs.items():
        for engine in b.ENGINES:
            for key in b.KEYS:
                trials = list(schedules(group,engine,key))
                scores = [prev.margins(m,b.PEERS) for _,_,m,_,_ in trials]
                best = [n for n in b.PEERS if any(s[n]==min(s.values()) for s in scores)]
                yield [word,engine,key,*(score(trials,names) for names in FIELDS.values()),", ".join(best)]


def totals(rows):
    for label,keys in (("Previous 23",b.prev.KEYS),("Held out",("spray","rare","twins")),("All",b.KEYS)):
        for col,field in enumerate(FIELDS,3):
            counts = Counter(row[col] for row in rows if row[2] in keys)
            yield [label,field,*(counts[k] for k in OUTCOMES)]


def precision_changes(before,after):
    for raw,row in zip(before,after,strict=True):
        for column,field in enumerate(FIELDS,3):
            if raw[column]!=row[column]:
                yield [*row[:3],field,raw[column],row[column]]


def trace_table(paths):
    rows = [[w,k,n,*(f"{v:,}" for v in counts)]
            for w,group in paths.items() for k,data in group.items() for n,counts in data.items()]
    return table(["Width","Input","Build","Scans","Empty blocks","Single updates","Two hits","Individual rows"],rows)


def render(folder=ROOT,rebuilt=False,with_webkit=False):
    runs,builds,versions,optimized,elapsed = validate(folder,rebuilt,with_webkit)
    rows = list(comparisons(runs))
    return "\n\n".join([
        "## Results",
        table(["Patterns","Comparator","Leads","Ties","Uncertain","Losses"],totals(rows)),
        "### Precision check",
        "These decisions changed when we required leads and losses to survive rounding the medians "
        "and duplicate gap to the nearest half nanosecond. The recorded samples are unchanged.",
        table(["Width","Engine","Input","Comparator","Raw rule","Reported"],
              precision_changes(comparisons(runs,raw_verdict),rows)),
        "### All comparisons",
        "The last column lists each peer whose margin against its local copy of Slop was smallest in "
        "at least one schedule. Negative margins favor the peer. Times below are rounded.",
        table(["Width","Engine","Input",*FIELDS,"Smallest margins"],rows),
        "## Which rows ran individually",
        "An empty block has no valid readings. Single updates count blocks processed directly by "
        "the new path. Two hits count short retries chosen by the new bit test. The individual loop "
        "excludes classified groups and the final three readings. Prior is 4cceb52.",
        trace_table(read(folder/"trace.json")),
        "## Generated code",
        "Wasm bytes cover the module. V8 instruction bytes and WebKit disassembly lines cover the "
        "batch function. The last column compares the two normalized WebKit listings.",
        table(["Width","Program","Wasm bytes","V8 bytes","Open lines","Reserved lines","WebKit code"],
              shared.code_rows(builds,optimized,code.WEBKIT)),
        "## Run records",
        "Elapsed seconds include startup, preparation and checks. Timed seconds include only recorded calls. "
        "The [observer times](history/window-sparse/elapsed.json) are relative to each run.",
        table(["Run","Rounds","Calls","Zeros","Elapsed s","Timed s","Host samples","Warnings"],
              shared.run_rows(runs,elapsed,ROOT.name)),
        "## Medians in milliseconds",
        "The first six times come from the loops group and the second six come from the vectors group. "
        "Slop B is the duplicate in each group. Gap is the larger difference between copies. "
        "Zero marks a zero-duration sample in either group.",
        *("### "+word+" on "+LABELS[e]+" "+versions[e]+"\n\n"+prev.schedules_table(group,e,b)
          for word,group in runs.items() for e in b.ENGINES)])


def published():
    parts = (b.SRC/"window-sparse.md").read_text().split(MARK)
    if len(parts)!=2 or parts[1]!=render()+"\n":
        raise ValueError("Changed sparse window tables")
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
