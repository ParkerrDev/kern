"""Controlled map queries and collision patterns for the ten pinned CPU executables."""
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
ROWS, SEED = 65536, 348179
PROGRAMS = ("Kern","Previous","Rust","GCC","Clang")
MODES = ("process","prepared")
CASES = ("hits","misses","mixed","updates","clusters")
RAW, SUMMARY = "lex-queries.json.gz", "lex-queries-intervals.json"
BLOCKS, WARMUPS = 30, 3


def population(case):
    require(case in CASES,"unknown map case")
    count = ROWS//16 if case=="updates" else ROWS
    if case=="clusters":
        # A permutation of 4096 groups, each starting 32 slots apart. Within
        # each group the sixteen distinct keys have the same low 17 bits.
        permuted = ((i*40503)%ROWS for i in range(count))
        return [32*(j//16) + (j%16)*2**17 for j in permuted]
    return [(i*0x1e3779b2) % 2**31 for i in range(count)]


@cache
def request(case):
    keys = population(case)
    rng = random.Random(SEED)
    values = [rng.getrandbits(32) for _ in range(ROWS)]
    last = ROWS - len(keys)
    values[last:last+2] = [0,2**32-1]
    order = list(range(ROWS))*2
    rng.shuffle(order)
    flags = [True,False]*ROWS
    rng.shuffle(flags)
    if case in ("hits","misses"):
        flags = [case=="hits"]*len(flags)
    # Predict each result from its final write index, independently of the
    # dictionary oracle. Setting the high bit preserves the starting slot.
    queries, output = [], bytearray(1)
    for i,hit in zip(order,flags,strict=True):
        pos = i % len(keys)
        queries.append(keys[pos] + (0 if hit else 2**31))
        output.extend(pack("<BI",hit,values[last+pos] if hit else 0))
    data = b"".join(pack("<IIII",keys[i%len(keys)],v,queries[2*i],queries[2*i+1])
                    for i,v in enumerate(values))
    item = vector(case,"hash_map_lookup",data)
    require(len(data)==2**20 and answer(item.operation,item.packet)==output,"map oracle disagreement")
    meta = dict(packet=digest(item.packet),output=digest(output),input_bytes=len(data),
                distinct=len(keys),homes=len({k%(2*ROWS) for k in keys}),hits=sum(flags))
    return item,bytes(output),meta


def plan(revision=REVISION, *, fresh=False):
    require(revision in ("gather","probe","lanes","radix",REVISION),"unknown map study")
    require(not fresh or revision==REVISION,"cannot recollect a prior study")
    script = ROOT if fresh else ROOT/"history"/revision
    sources = ("map_workloads.py","measure.py","generate.py","oracle.py","../stats/timings.py")
    if fresh:
        sources += ("rebuild.py",)
    return dict(**compare.MARKERS,revision=revision,records=ROWS,seed=SEED,blocks=BLOCKS,
                warmups=WARMUPS,programs=list(PROGRAMS),modes=list(MODES),
                fixtures={case:request(case)[2] for case in CASES},
                sources={p:digest(((script if p=="map_workloads.py" else ROOT)/p).read_bytes()) for p in sources})


def schedule():
    rng = random.Random(SEED)
    cells = [(mode,case) for mode in MODES for case in CASES]
    for block in range(-WARMUPS,BLOCKS):
        for mode,case in rng.sample(cells,len(cells)):
            yield block,mode,case,rng.sample(PROGRAMS,len(PROGRAMS))


def validate(record,revision=REVISION, *, fresh=False):
    require(canonical(record["plan"])==canonical(plan(revision,fresh=fresh)),"changed map plan")
    require((record["host"]["machine"],record["host"]["os"])==("x86_64","Linux"),"wrong host")
    compare.validate_images(record,True,revision)
    pairs = {}
    for row,(block,mode,case,order) in zip(record["rows"],schedule(),strict=True):
        require(type(row["block"]) is int and (row["block"],row["mode"],row["case"])==
                (block,mode,case),"changed map schedule")
        wanted = record["plan"]["fixtures"][case]["output"]
        times = {p:compare.duration(t,p,mode,wanted) for p,t in zip(order,row["trials"],strict=True)}
        if block<0:
            continue
        for peer in PROGRAMS[1:]:
            first = "candidate" if order.index("Kern")<order.index(peer) else "baseline"
            pairs.setdefault(f"{mode}/{case}/{peer}",[]).append(dict(block=str(block),
                candidate=times["Kern"],baseline=times[peer],first=first,candidate_ok=True,baseline_ok=True))
    require(len(pairs)==40 and all(len(v)==BLOCKS for v in pairs.values()),"incomplete map pairs")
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
    require(revision in ("gather","probe","lanes","radix",REVISION),"unknown map study")
    raw = (folder/f"{revision}-queries.json.gz").read_bytes()
    record = json.loads(gzip.decompress(raw))
    summary = json.loads((folder/f"{revision}-queries-intervals.json").read_bytes())
    fresh = folder.resolve()!=compare.BENCH and "rebuild.py" in record["plan"]["sources"]
    pairs = validate(record,revision,fresh=fresh)
    require(canonical(summary)==canonical(compare.estimates(pairs,raw)),"stale map intervals")
    return record,summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--out",type=Path)
    group.add_argument("--replay",type=Path,default=compare.BENCH)
    archive = parser.add_mutually_exclusive_group()
    archive.add_argument("--radix",action="store_const",const="radix",default=REVISION,dest="revision",
                         help="replay the archived packed sort trial")
    archive.add_argument("--lanes",action="store_const",const="lanes",default=REVISION,dest="revision",
                         help="replay the archived cached search trial")
    archive.add_argument("--probe",action="store_const",const="probe",default=REVISION,dest="revision",
                         help="replay the archived direct lookup trial")
    archive.add_argument("--gather",action="store_const",const="gather",default=REVISION,dest="revision",
                        help="replay the archived strided insertion trial")
    args = parser.parse_args()
    if args.revision!=REVISION and args.out:
        parser.error("archived studies are replay only")
    if args.out:
        collect(args.out.resolve())
    report,table = replay(args.out or args.replay,args.revision)
    print(len(report["rows"])*len(PROGRAMS),"launches including warmups,",
          table["family_size"],"unscored comparisons")
