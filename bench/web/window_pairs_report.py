"""Verify the paired update data, executable controls and published comparisons."""
import argparse
from collections import Counter
from functools import partial
import csv
import gzip
import io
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
import window_sparse_report as sparse
import window_pairs_code as code
import window_pairs_trace as trace
from window_dual import old,BASE,HERE
from window_pairs_code import b

ROOT = b.SRC/"history/window-pairs"
MARK = "<!-- window pairs results -->\n\n"
PANELS = {p+"-"+tag:(names,n) for tag,n in b.LAYOUTS.items() for p,names in b.PANELS.items()}
TAGS = {word:(*code.PROBES,*PANELS) for word in old.WIDTHS}
RAW = ("builds.json","code.json.gz","webkit.json.gz","elapsed.json",
       *(w+"-"+tag+".json" for w,tags in TAGS.items() for tag in tags))
FILES = (*RAW,"trace.json","comparisons.csv")
HASHES = {"i32":dict(sparse.HASHES["i32"],mist=3952716628,shower=4219425428,triplets=2667245711),
          "i64":dict(sparse.HASHES["i64"],mist=1917521187,shower=17423090,triplets=1817111129)}
REJECTED = dict(sparse.REJECTED,mist=2031515,shower=1835054,triplets=2048900)
FIELDS = {"173575b":("Prior",),"Zig":("Zig",),"C pairs":("C pairs",),
          "Previous six":b.prev.PEERS,"All seven":b.PEERS}
schedules = partial(prev.schedules,study=b)
# Every peer, including Prior, occurs in exactly one panel. Keep the
# conservative clock precision check from the previous study.
verdict = partial(sparse.verdict,resolve=prev.verdict)


def archive(folder):
    paths = trace.collect()
    shared.archive(folder,HERE,TAGS,RAW,code.webkit)
    (folder/"trace.json").write_text(json.dumps(paths,indent=2)+"\n")
    builds = read(folder/"builds.json")
    optimized = json.loads(gzip.decompress((folder/"webkit.json.gz").read_bytes()))
    runs,_,versions,_,_ = shared.read_trials(folder,builds,optimized,TAGS,check_run)
    (folder/"comparisons.csv").write_bytes(csv_text(runs,versions).encode())
    (folder/"SHA256SUMS").write_text(prior.manifest(folder,FILES))


def check_build(builds,listings,optimized):
    counts = {}
    for word,width in old.WIDTHS.items():
        stores = dict.fromkeys(code.PROGRAMS,3*width//2)
        stores.update(Double=6,Early=6,Shared=6,Four=12,Six=18,Half=6,Line=8,
                      Partial=2 if width==4 else 16)
        stores["C pairs"] = 5 if width==4 else 10
        counts[word] = stores
        for name in ("Prior","Keep","Masked"):
            stores[name] = 4
    prev.check_programs(builds,listings,optimized,code,"Slop","Gate",counts)


def check_sdk(builds):
    path = ROOT.parent/"d229168/footprint.json"
    if sha256(path.read_bytes()).hexdigest()!="6e58fcc5a153822d22b9174acabbfa7ecd83f31bc5754ed61250aaf7b9b795ae":
        raise ValueError("Changed d229168 SDK record")
    prev.check_modules(builds,read(path)["current"]["modules"],BASE)


def check_run(word,tag,data,meta,versions):
    prev.check_trial(word,tag,data,meta,versions,code,PANELS,HASHES,REJECTED)


def validate(folder=ROOT,rebuilt=False,with_webkit=False):
    if (folder/"SHA256SUMS").read_text()!=prior.manifest(folder,FILES):
        raise ValueError("Changed paired update archive")
    builds = read(folder/"builds.json")
    listings,optimized = [json.loads(gzip.decompress((folder/f).read_bytes())) for f in FILES[1:3]]
    check_build(builds,listings,optimized)
    paths = read(folder/"trace.json")
    trace.check(paths,REJECTED)
    if rebuilt and (prior.rebuild(HERE)!=(builds,listings) or paths!=trace.collect()):
        raise ValueError("Build, V8 listing or path counts differ")
    if with_webkit and code.webkit(builds)!=optimized:
        raise ValueError("WebKit disassembly differs")
    return checked_trials(folder,builds,optimized)


def comparisons(runs):
    for word,group in runs.items():
        for engine in b.ENGINES:
            for key in b.KEYS:
                trials = list(schedules(group,engine,key))
                scores = [prev.margins(m,b.PEERS) for _,_,m,_,_ in trials]
                best = [n for n in b.PEERS if any(s[n]==min(s.values()) for s in scores)]
                yield [word,engine,key,*(verdict(trials,names) for names in FIELDS.values()),", ".join(best)]


def totals(rows):
    for label,keys in (("Previous 26",b.prev.KEYS),("Held out",("mist","shower","triplets")),("All",b.KEYS)):
        for col,field in enumerate(FIELDS,3):
            counts = Counter(row[col] for row in rows if row[2] in keys)
            yield [label,field,*(counts[k] for k in OUTCOMES)]


def csv_text(runs,versions):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream,lineterminator="\n")
    peers = ("Prior",*b.PEERS)
    names = [p.lower().replace(" ","_") for p in peers]
    writer.writerow(["width","engine","version","input","held_out","valid_rows",*names,
                     "previous_six","all_seven","smallest_margins","zero_samples",
                     "min_margin_ms","max_margin_ms","max_duplicate_gap_ms"])
    for word,engine,key,_,_,_,six,seven,best in comparisons(runs):
        group = runs[word]
        trials = list(schedules(group,engine,key))
        outcomes = [verdict(trials,(name,)) for name in peers]
        margins = [min(prev.margins(m,b.PEERS).values()) for _,_,m,_,_ in trials]
        gaps = [gap for _,_,_,gap,_ in trials]
        zeros = sum(values.count(0) for tag in PANELS for side in b.r.SIDES
                    for values in shared.samples(group,tag,side,engine,key).values())
        writer.writerow([word,engine,versions[engine],key,int(key not in b.prev.KEYS),
                         old.ROWS-REJECTED[key],*outcomes,six,seven,best,zeros,
                         *(f"{t:.9f}" for t in (min(margins),max(margins),max(gaps)))])
    return stream.getvalue()


def checked_trials(folder,builds,optimized):
    data = shared.read_trials(folder,builds,optimized,TAGS,check_run)
    if (folder/"comparisons.csv").read_bytes()!=csv_text(data[0],data[2]).encode():
        raise ValueError("Changed paired update comparisons")
    return data


def selection(runs):
    # Report the target and one tradeoff for each experiment. No
    # prototype contributes to the scored field or its duplicate gap.
    other = dict(dual="scattered",widths="dense",masked="rotate",active="twins",
                 close="salt",planned="steps",gated="steps")
    for tag,probe in code.PROBES.items():
        for word,group in runs.items():
            for key in ("spray",other[tag]):
                for engine in probe.ENGINES:
                    sides = [shared.medians(shared.samples(group,tag,side,engine,key)) for side in b.r.SIDES]
                    times = [" / ".join(f"{m[name]:.3f}" for m in sides) for name in probe.NAMES]
                    yield [tag,word,key,LABELS[engine],", ".join(probe.NAMES[1:]),*times]


def trace_table(paths):
    rows = [[w,k,n,*(f"{v:,}" for v in counts)]
            for w,group in paths.items() for k,data in group.items() for n,counts in data.items()]
    return table(["Width","Input","Build","Scans","Skipped","Idle","Single","Pair","Retry","Individual rows","Three","More"],rows)


def render(folder=ROOT,rebuilt=False,with_webkit=False):
    runs,builds,versions,optimized,elapsed = validate(folder,rebuilt,with_webkit)
    rows = list(comparisons(runs))
    return "\n\n".join([
        "## Results",
        table(["Patterns","Comparator","Leads","Ties","Uncertain","Losses"],totals(rows)),
        "### All comparisons",
        "The [CSV](history/window-pairs/comparisons.csv) has a row for each width, engine and input. It "
        "includes each individual verdict, the minimum and maximum field margin, the maximum duplicate "
        "gap and the number of zero-duration samples. Margins and gaps are in milliseconds.",
        "Each name in the last column had the smallest margin against its local copy of Slop in at least "
        "one schedule. A negative margin favors the peer. The comparisons use unrounded samples and the "
        "precision check described above.",
        table(["Width","Engine","Input",*FIELDS,"Smallest margins"],rows),
        "## Prototype medians",
        "Each cell shows forward / reverse medians in milliseconds for Spray or one contrasting "
        "input. A, B and C follow the listed order. Four instances ran per experiment, including "
        "the previous compiler. Each instance had four samples per order. See the run records for "
        "all thirteen inputs. These measurements did not enter the scored comparison.",
        table(["Study","Width","Input","Engine","A, B, C","Prior","A","B","C"],selection(runs)),
        "## Execution counts",
        "Skipped and Idle count empty blocks. Idle rewrites the current private cell with its previous "
        "value. Single and Pair count blocks updated directly. Retry counts two-hit blocks sent to the "
        "individual loop. Individual rows omit classified groups and the last three readings. Three and "
        "More count new scans that stop on exactly three or on more than three matches. These last "
        "two counters apply only to the new scan and are set to zero for Prior.",
        trace_table(read(folder/"trace.json")),
        "## Generated code",
        "Wasm bytes cover the module. V8 instruction bytes and WebKit disassembly lines cover the "
        "batch function. The last column compares the two normalized WebKit listings.",
        table(["Width","Program","Wasm bytes","V8 bytes","Open lines","Reserved lines","WebKit code"],
              shared.code_rows(builds,optimized,code.WEBKIT)),
        "## Run records",
        "Elapsed seconds include startup, preparation and checks. Timed seconds include only recorded calls. "
        "The [observer times](history/window-pairs/elapsed.json) are relative to each run.",
        table(["Run","Rounds","Calls","Zeros","Elapsed s","Timed s","Host samples","Warnings"],
              shared.run_rows(runs,elapsed,ROOT.name)),
        "## Medians in milliseconds",
        "The loops group occupies the first six timing columns and the vectors group the next six. "
        "Slop B duplicates Slop. Gap gives the larger difference between copies. Zero marks any "
        "zero-duration sample in either group.",
        *("### "+word+" on "+LABELS[e]+" "+versions[e]+"\n\n"+prev.schedules_table(group,e,b)
          for word,group in runs.items() for e in b.ENGINES)])


def published():
    parts = (b.SRC/"window-pairs.md").read_text().split(MARK)
    if len(parts)!=2 or parts[1]!=render()+"\n":
        raise ValueError("Changed paired update tables")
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
