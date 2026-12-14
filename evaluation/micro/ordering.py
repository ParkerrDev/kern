"""Stable ordering across key widths, ties and input order on the pinned CPU programs."""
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
ROWS, SEED = 131072, 205387
PROGRAMS = ("Kern","Previous","Rust","GCC","Clang")
MODES = ("process","prepared")
CASES = ("wide","sparse","two","equal","ascending","descending","reverse_ties")
RAW, SUMMARY = "lex-sort.json.gz", "lex-sort-intervals.json"
BLOCKS, WARMUPS = 30, 3


def population(case):
    require(case in CASES,"unknown ordering case")
    rng = random.Random(SEED)
    ranks = list(range(ROWS))
    if case in ("descending","reverse_ties"):
        ranks.reverse()
    elif case!="ascending":
        rng.shuffle(ranks)
    if case=="equal":
        return [0xffffffff], [0]*ROWS
    if case=="two":
        return [0,0xffffffff], [r%2 for r in ranks]
    if case=="sparse":
        return [((r//16)<<24)|(r%16) for r in range(4096)], [r%4096 for r in ranks]
    # Sample one key per disjoint interval, then permute its known rank.
    keys = [r*32768+rng.randrange(32768) for r in range(ROWS)]
    if case=="reverse_ties":
        return keys[::4], [r//4 for r in ranks]
    return keys,ranks


@cache
def request(case):
    keys,ranks = population(case)
    require(all(x<y for x,y in zip(keys,keys[1:])),"unordered rank table")
    data = bytearray()
    buckets = [bytearray() for _ in keys]
    for index,rank in enumerate(ranks):
        # A nonmonotone bijection makes even ties sensitive to reordering.
        row = pack("<II",keys[rank],((index+1)*0x9e3779b1) & 0xffffffff)
        data.extend(row)
        buckets[rank].extend(row)
    item = vector(case,"stable_sort",bytes(data))
    output = b"\0" + b"".join(buckets)
    require(len(data)==2**20 and answer(item.operation,item.packet)==output,"ordering oracle disagreement")
    meta = dict(packet=digest(item.packet),output=digest(output),input_bytes=len(data),
                distinct=len(keys),varying=sum(len({(k>>shift)&255 for k in keys})>1 for shift in range(0,32,8)))
    return item,output,meta


def plan(revision=REVISION, *, fresh=False):
    require(revision in ("radix",REVISION),"unknown ordering study")
    require(not fresh or revision==REVISION,"cannot recollect a prior study")
    script = ROOT if fresh else ROOT/"history"/revision
    scripts = ("ordering.py","measure.py","generate.py","oracle.py","../stats/timings.py")
    if fresh:
        scripts += ("rebuild.py",)
    return dict(**compare.MARKERS,revision=revision,records=ROWS,seed=SEED,blocks=BLOCKS,
                warmups=WARMUPS,programs=list(PROGRAMS),modes=list(MODES),
                fixtures={case:request(case)[2] for case in CASES},
                sources={p:digest(((script if p=="ordering.py" else ROOT)/p).read_bytes()) for p in scripts})


def schedule():
    rng = random.Random(SEED)
    cells = [(mode,case) for mode in MODES for case in CASES]
    for block in range(-WARMUPS,BLOCKS):
        for mode,case in rng.sample(cells,len(cells)):
            yield block,mode,case,rng.sample(PROGRAMS,len(PROGRAMS))


def validate(record,revision=REVISION, *, fresh=False):
    require(canonical(record["plan"])==canonical(plan(revision,fresh=fresh)),"changed ordering plan")
    require((record["host"]["machine"],record["host"]["os"])==("x86_64","Linux"),"wrong host")
    compare.validate_images(record,True,revision)
    pairs = {}
    for row,(block,mode,case,order) in zip(record["rows"],schedule(),strict=True):
        require(type(row["block"]) is int and (row["block"],row["mode"],row["case"])==
                (block,mode,case),"changed ordering schedule")
        wanted = record["plan"]["fixtures"][case]["output"]
        times = {p:compare.duration(t,p,mode,wanted) for p,t in zip(order,row["trials"],strict=True)}
        if block<0:
            continue
        for peer in PROGRAMS[1:]:
            first = "candidate" if order.index("Kern")<order.index(peer) else "baseline"
            pairs.setdefault(f"{mode}/{case}/{peer}",[]).append(dict(block=str(block),
                candidate=times["Kern"],baseline=times[peer],first=first,candidate_ok=True,baseline_ok=True))
    require(len(pairs)==len(MODES)*len(CASES)*(len(PROGRAMS)-1) and all(len(v)==BLOCKS for v in pairs.values()),"incomplete ordering pairs")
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
    for block,mode,case,order in schedule():
        item,out,_ = request(case)
        trials = [dict(name=p,**measure.trial(programs[mode][p],item,out,mode=="prepared")) for p in order]
        rows.append(dict(block=block,mode=mode,case=case,trials=trials))
    require(record==identity(),"inputs changed while measuring")
    record["rows"] = rows
    pairs = validate(record,fresh=True)
    raw = gzip.compress(canonical(record),mtime=0)
    (folder/RAW).write_bytes(raw)
    estimates = compare.estimates(pairs,raw)
    (folder/SUMMARY).write_text(json.dumps(estimates,indent=2,allow_nan=False)+"\n")


def replay(folder=compare.BENCH,revision=REVISION):
    require(revision in ("radix",REVISION),"unknown ordering study")
    raw = (folder/f"{revision}-sort.json.gz").read_bytes()
    record = json.loads(gzip.decompress(raw))
    summary = json.loads((folder/f"{revision}-sort-intervals.json").read_bytes())
    fresh = folder.resolve()!=compare.BENCH and "rebuild.py" in record["plan"]["sources"]
    pairs = validate(record,revision,fresh=fresh)
    require(canonical(summary)==canonical(compare.estimates(pairs,raw)),"stale ordering intervals")
    return record,summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--out",type=Path)
    group.add_argument("--replay",type=Path,default=compare.BENCH)
    parser.add_argument("--radix",action="store_const",const="radix",default=REVISION,dest="revision",
                        help="replay the original packed sort trial")
    args = parser.parse_args()
    if args.out and args.revision!=REVISION:
        parser.error("archived studies are replay only")
    if args.out:
        collect(args.out.resolve())
    report,table = replay(args.out or args.replay,args.revision)
    print(len(report["rows"])*len(PROGRAMS),"launches including warmups,",
          table["family_size"],"unscored comparisons")
