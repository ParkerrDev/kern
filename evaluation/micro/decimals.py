"""Supplemental field-width study for the pinned compiler and four baselines."""
import argparse
from functools import cache
import gzip
import json
from pathlib import Path
import random
from struct import pack

from . import ROOT, answer, canonical, digest
from . import compare, images, measure
from .generate import vector
from ..contract import require

REVISION = "lex"
ROWS, SEED = 49152, 880819
RAW = "lex-widths.json.gz"
INTERVALS = "lex-widths-intervals.json"
CASES = ("short", "counter", "mixed", "wide", "limits")
PROGRAMS = ("Kern", "Previous", "Rust", "GCC", "Clang")
MODES = ("process", "prepared")
BLOCKS, WARMUPS = 30, 3


def values(name):
    rng = random.Random(f"{SEED}/{name}")
    for i in range(ROWS):
        if name == "short":
            yield rng.randint(-999,999)
        elif name == "counter":
            yield i
        elif name == "mixed":
            width = rng.randint(1,19)
            magnitude = rng.randint(10**(width-1),min(10**width-1,2**63-1))
            yield rng.choice((-magnitude,magnitude))
        elif name == "wide":
            yield rng.randrange(-2**63,2**63)
        elif name == "limits":
            yield -2**63+i//2 if i%2==0 else (2**63-1)-i//2
        else:
            raise ValueError("unknown signed number distribution")


@cache
def request(name):
    numbers = list(values(name))
    text = "".join(f"{n}\n" for n in numbers).encode("ascii")
    require(len(text)<=2**20 and len(numbers)==ROWS,"field count or input capacity")
    item = vector(name,"integer_parse",text)
    output = b"\0"+pack(f"<{ROWS}q",*numbers)
    require(answer(item.operation,item.packet)==output,"decimal oracle disagreement")
    return item,output,len(text)


def plan(revision=REVISION, *, fresh=False):
    require(revision in ("decimal","fields","seek","gather","probe","lanes","radix",REVISION),"unknown field-width study")
    require(not fresh or revision==REVISION,"cannot recollect a prior study")
    script = ROOT if fresh else ROOT/"history"/revision
    fixtures = {}
    for name in CASES:
        item,output,size = request(name)
        fixtures[name] = dict(input_bytes=size,packet=digest(item.packet),output=digest(output))
    sources = ("decimals.py","measure.py","generate.py","oracle.py","../stats/timings.py")
    if fresh:
        sources += ("rebuild.py",)
    return dict(**compare.MARKERS,revision=revision,fields=ROWS,seed=SEED,blocks=BLOCKS,
                warmups=WARMUPS,fixtures=fixtures,programs=list(PROGRAMS),modes=list(MODES),
                sources={p:digest(((script if p=="decimals.py" else ROOT)/p).read_bytes()) for p in sources})


def schedule():
    rng = random.Random(SEED)
    combinations = [(mode,name) for mode in MODES for name in CASES]
    for block in range(-WARMUPS,BLOCKS):
        for mode,name in rng.sample(combinations,len(combinations)):
            yield block,mode,name,rng.sample(PROGRAMS,len(PROGRAMS))


def validate(record,revision=REVISION, *, fresh=False):
    require(canonical(record["plan"])==canonical(plan(revision,fresh=fresh)),"changed width study")
    require(record["host"]["os"]=="Linux" and record["host"]["machine"]=="x86_64","wrong host")
    compare.validate_images(record,True,revision)
    pairs = {}
    for row,(block,mode,name,order) in zip(record["rows"],schedule(),strict=True):
        require(type(row["block"]) is int and (row["block"],row["mode"],row["case"])==
                (block,mode,name),"changed width schedule")
        wanted = record["plan"]["fixtures"][name]["output"]
        times = {p:compare.duration(t,p,mode,wanted) for p,t in zip(order,row["trials"],strict=True)}
        if block<0:
            continue
        for peer in PROGRAMS[1:]:
            first = "candidate" if order.index("Kern") < order.index(peer) else "baseline"
            pairs.setdefault(f"{mode}/{name}/{peer}",[]).append(dict(
                block=str(block),first=first,candidate_ok=True,baseline_ok=True,
                candidate=times["Kern"],baseline=times[peer]))
    require(len(pairs)==40 and all(len(v)==BLOCKS for v in pairs.values()),"missing pairs")
    return pairs


def collect(folder):
    folder.mkdir(parents=True)
    from .rebuild import study_compiler
    compiler = study_compiler(folder,REVISION)
    programs = {m:{p:images.build(folder,m,p,revision=REVISION,compiler=compiler)
                   for p in PROGRAMS} for m in MODES}
    def identity():
        return dict(plan=plan(fresh=True),host=compare.host(),tools=images.tool_info(compiler),
                    images=images.describe(programs,REVISION))
    record = identity()
    compare.validate_images(record,True,REVISION)
    rows = []
    for block,mode,name,order in schedule():
        item,out,_ = request(name)
        trials = [dict(name=p,**measure.trial(programs[mode][p],item,out,mode=="prepared")) for p in order]
        rows.append(dict(block=block,mode=mode,case=name,trials=trials))
    require(record==identity(),"inputs changed while measuring")
    record["rows"] = rows
    pairs = validate(record,fresh=True)
    raw = gzip.compress(canonical(record),mtime=0)
    (folder/RAW).write_bytes(raw)
    estimates = compare.estimates(pairs,raw)
    (folder/INTERVALS).write_text(json.dumps(estimates,indent=2,allow_nan=False)+"\n")


def replay(folder=compare.BENCH,revision=REVISION):
    raw = (folder/f"{revision}-widths.json.gz").read_bytes()
    record = json.loads(gzip.decompress(raw))
    summary = json.loads((folder/f"{revision}-widths-intervals.json").read_bytes())
    fresh = folder.resolve()!=compare.BENCH and "rebuild.py" in record["plan"]["sources"]
    pairs = validate(record,revision,fresh=fresh)
    require(canonical(summary)==canonical(compare.estimates(pairs,raw)),"stale width intervals")
    return record,summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--out",type=Path)
    group.add_argument("--replay",type=Path,default=compare.BENCH)
    history = parser.add_mutually_exclusive_group()
    for name in ("radix","lanes","probe","gather","seek","fields","decimal"):
        history.add_argument("--"+name,action="store_const",const=name,dest="revision",
                             help="replay the archived "+name+" study")
    parser.set_defaults(revision=REVISION)
    args = parser.parse_args()
    if args.revision!=REVISION and args.out:
        parser.error("archived studies are replay only")
    if args.out:
        collect(args.out.resolve())
    report,table = replay(args.out or args.replay,args.revision)
    print(len(report["rows"])*len(PROGRAMS),"launches including warmups,",
          table["family_size"],"unscored comparisons")
