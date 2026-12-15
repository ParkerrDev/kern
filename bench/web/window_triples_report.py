"""Verify the adjacent triple data, executable controls and published comparisons."""
import argparse
from collections import Counter
from functools import partial
import csv
import gzip
import io
import json
import re
import sys
from hashlib import sha256
from pathlib import Path

from byte_report import OUTCOMES
from filter_report import LABELS
from footprint import verify
import window_pairs_report as pairs
from pair_report import read
from scan_report import table
import window_order_report as shared
import window_report as prior
import window_resume_report as prev
import window_sparse_report as sparse
import window_triples_code as code
import window_triples_trace as trace
from window_triple import old,BASE,HERE
from window_triples_code import b

ROOT = b.SRC/"history/window-triples"
MARK = "<!-- window triples results -->\n\n"
PANELS = {p+"-"+tag:(names,n) for tag,n in b.LAYOUTS.items() for p,names in b.PANELS.items()}
TAGS = {word:(*code.PROBES,*PANELS) for word in old.WIDTHS}
RAW = ("builds.json","code.json.gz","webkit.json.gz","elapsed.json",
       *(w+"-"+tag+".json" for w,tags in TAGS.items() for tag in tags))
FILES = (*RAW,"trace.json","comparisons.csv")
HASHES = {"i32":dict(pairs.HASHES["i32"],steady=3733420638,broken=2946173398,quartets=1508510955),
          "i64":dict(pairs.HASHES["i64"],steady=3972951229,broken=842100437,quartets=3841699060)}
REJECTED = dict(pairs.REJECTED,steady=2048383,broken=2049647,quartets=2033811)
FIELDS = {"d229168":("Prior",),"Zig":("Zig",),"Rust":("Rust",),"C triples":("C triples",),
          "Previous seven":b.prev.PEERS,"All nine":b.PEERS}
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
    hashes = {w:{n:m["sha256"] for n,m in data["modules"].items()} for w,data in builds.items()}
    if sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()!=(
            "216fa263d3963e1dfe53359e080225fe2e325bfaa06d21774064d456ebcadcd4"):
        raise ValueError("Changed module digest")
    counts = {}
    for word,width in old.WIDTHS.items():
        stores = dict.fromkeys(code.PROGRAMS,2*width)
        stores.update(Rust=0,Prior=3*width//2,Packed=3*width//2,Small=width,
                      Edge=7*width//4,Phase=7*width//4,Fewer=7*width//4)
        stores["C triples"] = 7*width//4
        counts[word] = stores
        if builds[word]["modules"]["Rust"]!=read(b.ROLLING)[word]["modules"]["Rust"]:
            raise ValueError("Changed Rust control")
    prev.check_programs(builds,listings,optimized,code,"Slop",b.SELECTED,counts)


def check_sdk(builds):
    prev.check_modules(builds,verify()[1],BASE)


def check_run(word,tag,data,meta,versions):
    prev.check_trial(word,tag,data,meta,versions,code,PANELS,HASHES,REJECTED)


def check_webkit(builds,saved,fresh):
    # Keep raw captures intact. In the second build only the two
    # displacements moved together and one AND exchanged its sources.
    for word,layouts in saved.items():
        for tag,group in layouts.items():
            for name,record in group.items():
                other = fresh[word][tag][name]
                if record==other:
                    continue
                code.common.jsc.check(other,builds[word]["modules"][name])
                a,b = record["lines"],other["lines"]
                diff = [(x,y) for x,y in zip(a,b,strict=True) if x!=y]
                if word=="i64" and name=="Slop" and moved_loads(tag,diff):
                    print(word,tag,name,"two load displacements changed",file=sys.stderr)
                    continue
                if (word,tag,name)==("i64","open","C triples") and diff==[
                        ("2d4 mov %rdi, %rsi","2d4 mov %r10, %rsi"),
                        ("2d7 and %r10, %rsi","2d7 and %rdi, %rsi")]:
                    print(word,tag,name,"AND inputs exchanged",file=sys.stderr)
                    continue
                raise ValueError(f"WebKit disassembly differs for {word} {tag} {name}")


def moved_loads(tag,diff):
    if len(diff)!=2:
        return False
    offsets = {"open":("1a9","1b7"),"reserved":("1c2","1d0")}[tag]
    for pair in zip(*diff):
        values = []
        for line,offset,reg in zip(pair,offsets,(0,2),strict=True):
            match = re.fullmatch(offset+r" vmovupsx (-?0x[0-9a-f]+)\(%r12\), %xmm"+str(reg),line)
            if not match:
                return False
            values.append(int(match[1],16))
        if values[0]%16 or values[1]!=values[0]+16 or not -2**31<=values[0]<values[1]<2**31:
            return False
    return True


def validate(folder=ROOT,rebuilt=False,with_webkit=False):
    if (folder/"SHA256SUMS").read_text()!=prior.manifest(folder,FILES):
        raise ValueError("Changed adjacent triple archive")
    builds = read(folder/"builds.json")
    listings,optimized = [json.loads(gzip.decompress((folder/f).read_bytes())) for f in FILES[1:3]]
    check_build(builds,listings,optimized)
    paths = read(folder/"trace.json")
    trace.check(paths,REJECTED)
    if rebuilt and (prior.rebuild(HERE)!=(builds,listings) or paths!=trace.collect()):
        raise ValueError("Build, V8 listing or path counts differ")
    if with_webkit:
        check_webkit(builds,optimized,code.webkit(builds))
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
    for label,keys in (("Previous 29",b.prev.KEYS),("Held out",("steady","broken","quartets")),("All",b.KEYS)):
        for col,field in enumerate(FIELDS,3):
            counts = Counter(row[col] for row in rows if row[2] in keys)
            yield [label,field,*(counts[k] for k in OUTCOMES)]


def csv_text(runs,versions):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream,lineterminator="\n")
    peers = ("Prior",*b.PEERS)
    names = [p.lower().replace(" ","_") for p in peers]
    writer.writerow(["width","engine","version","input","held_out","valid_rows",*names,
                     "previous_seven","all_nine","smallest_margins","zero_samples",
                     "min_margin_ms","max_margin_ms","max_duplicate_gap_ms"])
    for word,engine,key,_,_,_,_,seven,nine,best in comparisons(runs):
        group = runs[word]
        trials = list(schedules(group,engine,key))
        outcomes = [verdict(trials,(name,)) for name in peers]
        margins = [min(prev.margins(m,b.PEERS).values()) for _,_,m,_,_ in trials]
        gaps = [gap for _,_,_,gap,_ in trials]
        zeros = sum(values.count(0) for tag in PANELS for side in b.r.SIDES
                    for values in shared.samples(group,tag,side,engine,key).values())
        writer.writerow([word,engine,versions[engine],key,int(key not in b.prev.KEYS),
                         old.ROWS-REJECTED[key],*outcomes,seven,nine,best,zeros,
                         *(f"{t:.9f}" for t in (min(margins),max(margins),max(gaps)))])
    return stream.getvalue()


def checked_trials(folder,builds,optimized):
    data = shared.read_trials(folder,builds,optimized,TAGS,check_run)
    if (folder/"comparisons.csv").read_bytes()!=csv_text(data[0],data[2]).encode():
        raise ValueError("Changed adjacent triple comparisons")
    return data


def selection(runs):
    for tag,probe in code.PROBES.items():
        for word,group in runs.items():
            for key in ("triplets","dense","spray"):
                for engine in probe.ENGINES:
                    sides = [shared.medians(shared.samples(group,tag,side,engine,key)) for side in b.r.SIDES]
                    times = [" / ".join(f"{m[name]:.3f}" for m in sides) for name in probe.NAMES]
                    yield [tag,word,key,LABELS[engine],", ".join(probe.NAMES[1:]),*times]


def trace_table(paths):
    rows = [[w,k,n,*(f"{v:,}" for v in counts)]
            for w,group in paths.items() for k,data in group.items() for n,counts in data.items()]
    return table(["Width","Input","Build","Scans","Skipped","Idle","Single","Pair","Triple","Individual rows","Three","More"],rows)


def render(folder=ROOT,rebuilt=False,with_webkit=False):
    runs,builds,versions,optimized,elapsed = validate(folder,rebuilt,with_webkit)
    rows = list(comparisons(runs))
    return "\n\n".join([
        "## Results",
        table(["Patterns","Comparator","Leads","Ties","Uncertain","Losses"],totals(rows)),
        "### All comparisons",
        "The [CSV](history/window-triples/comparisons.csv) has a row for each width, engine and input. It "
        "includes each individual verdict, the minimum and maximum field margin, the maximum duplicate "
        "gap and the number of zero-duration samples. Margins and gaps are in milliseconds.",
        "Each name in the last column had the smallest margin against its local copy of Slop in at least "
        "one schedule. A negative margin favors the peer. The comparisons use unrounded samples and the "
        "precision check described above.",
        table(["Width","Engine","Input",*FIELDS,"Smallest margins"],rows),
        "## Prototype medians",
        "Each cell shows forward / reverse medians in milliseconds for each "
        "listed input. A, B and C follow the listed order. Four instances ran per experiment, including "
        "the previous compiler. Each instance had four samples per order. See the run records for "
        "all fourteen inputs. These measurements did not enter the scored comparison.",
        table(["Study","Width","Input","Engine","A, B, C","Prior","A","B","C"],selection(runs)),
        "## Execution counts",
        "Skipped and Idle count empty blocks. Idle rewrites the current private cell with its previous "
        "value. Single, Pair and Triple count blocks updated directly. Individual rows omit classified "
        "groups and the final three rows. Three counts all blocks tested with three matches, including "
        "the adjacent triples processed directly. More counts blocks with at least four matches.",
        trace_table(read(folder/"trace.json")),
        "## Generated code",
        "Wasm bytes cover the module. V8 instruction bytes and WebKit disassembly lines cover the "
        "batch function. The last column compares the two normalized WebKit listings.",
        table(["Width","Program","Wasm bytes","V8 bytes","Open lines","Reserved lines","WebKit code"],
              shared.code_rows(builds,optimized,code.WEBKIT)),
        "## Run records",
        "Elapsed seconds include startup, preparation and checks. Timed seconds include only recorded calls. "
        "The [observer times](history/window-triples/elapsed.json) are relative to each run.",
        table(["Run","Rounds","Calls","Zeros","Elapsed s","Timed s","Host samples","Warnings"],
              shared.run_rows(runs,elapsed,ROOT.name)),
        "## Medians in milliseconds",
        "Each group has four timing columns. Slop B duplicates Slop. Gap is the largest absolute "
        "difference between copies within a group. Zero flags any zero sample in the five groups.",
        *("### "+word+" on "+LABELS[e]+" "+versions[e]+"\n\n"+prev.schedules_table(group,e,b)
          for word,group in runs.items() for e in b.ENGINES)])


def published():
    parts = (b.SRC/"window-triples.md").read_text().split(MARK)
    if len(parts)!=2 or parts[1]!=render()+"\n":
        raise ValueError("Changed adjacent triple tables")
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
