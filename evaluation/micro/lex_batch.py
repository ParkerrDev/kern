"""Paired warm-buffer comparisons of two emitted Kern helpers and checked memcmp."""
import argparse
import ctypes
from functools import cache
import gzip
from hashlib import shake_256
import json
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import time

from . import ROOT, canonical, digest, images, compare
from ..builds import prior_compiler
from ..contract import require

REVISION = "edges"
LENGTHS = (8,16,31,64,256,4093,4096,65536,1048576)
POSITIONS = ("early","middle","last","equal")
PROGRAMS = ("Kern","Previous","libc")
CASES = tuple((n,pos) for n in LENGTHS for pos in POSITIONS)
SEED, BLOCKS, WARMUPS = 805373,30,3
BENCH = compare.BENCH
RAW, SUMMARY = "edges-batch.json.gz","edges-batch-intervals.json"
PINS = ROOT/"history/edges-batch.json"
FLAGS = ["-std=c17","-O3","-Wall","-Wextra","-Werror","-fno-builtin-memcmp",
         "-fPIC","-shared","-Wl,-z,noexecstack"]


@cache
def fixture(n,pos):
    index = {"early":3,"middle":n//2,"last":n-1,"equal":n}[pos]
    a = shake_256(f"{SEED}/{n}".encode()).digest(n)
    b = bytearray(a)
    if index<n:
        b[index] ^= 128
        if index+1<n:
            # A later difference has the opposite sign.
            b[index+1] = 255 if a[index]>b[index] else 0
            a = a[:index+1]+bytes([255-b[index+1]])+a[index+2:]
    expected = (a>b)-(a<b)
    require(expected==(0 if index==n else 1 if a[index]>b[index] else -1),"wrong order")
    calls = min(1<<18,(1<<25)//(index+1))
    return a,bytes(b),calls,expected


def plan(revision=REVISION, *, fresh=False):
    require(not fresh or revision == REVISION, "cannot recollect a prior study")
    require(revision in ("lex",REVISION),"unknown comparison trial")
    sources = ["lex_batch.c","lex_batch.py","compare.py","../stats/timings.py",
               f"history/{revision}-images.json"]
    archived = {"lex_batch.py": revision, "compare.py": "lex"}
    cases = {}
    for n,pos in CASES:
        a,b,calls,result = fixture(n,pos)
        cases[f"{n}/{pos}"] = dict(left=digest(a),right=digest(b),calls=calls,result=result)
    return dict(**compare.MARKERS,blocks=BLOCKS,warmups=WARMUPS,seed=SEED,cases=cases,
                flags=FLAGS,programs=list(PROGRAMS),
                sources=compare.study_sources(sources, fresh, archived))


def schedule():
    rng = random.Random(SEED)
    for block in range(-WARMUPS,BLOCKS):
        for n,pos in rng.sample(CASES,len(CASES)):
            yield block,n,pos,rng.randrange(64),rng.randrange(64),rng.sample(PROGRAMS,len(PROGRAMS))


def command(work,*args):
    subprocess.run(args,cwd=work,check=True,timeout=60)


def extract(work,source,name,program,*,private=False):
    text = source.read_text()
    macros = text[text.index(".macro tx_byte_range"):text.index("tx_findbyte:")]
    block = text[text.index("tx_cmpbytes:"):text.index("tx_cmpbytes_end:")]
    (work/"compare.s").write_text(".intel_syntax noprefix\n.text\n"+macros+block)
    flags = ["--defsym","TX_PRIVATE_CACHE=1"] if private else []
    command(work,"as","--64",*flags,"compare.s","-o","compare.o")
    command(work,"objcopy","-O","binary","-j",".text","compare.o",name+".bin")
    raw = (work/(name+".bin")).read_bytes()
    require(len(raw)>64 and program.count(raw)==1,"comparison missing or repeated")
    return dict(sha256=digest(raw),size=len(raw),elf=digest(program))


def build(work,revision=REVISION):
    prior = work/"prior"
    prior.mkdir()
    prior_compiler.restore(prior,**{images.PREVIOUS[revision]:True})
    compiler = images.PROJECT/"kern-cross"
    current = images.PROJECT
    if revision in prior_compiler.CROSS:
        current = work/"current"
        current.mkdir()
        prior_compiler.restore(current,**{revision:True})
        compiler = work/"kern-cross"
        prior_compiler.build(compiler,cross=True,**{revision:True})
    pins = json.loads((ROOT/f"history/{revision}-images.json").read_bytes())
    helpers = {}
    assembly = [".intel_syntax noprefix",".text"]
    for name,base,label in (("current_compare",current,"Kern"),("previous_compare",prior,"Previous")):
        image = images.build(work,"process",label,revision=revision,compiler=compiler).read_bytes()
        require(digest(image)==pins["images"]["process"][label]["sha256"],"different ordinary image")
        helpers[label] = extract(work,base/"native/task/runtime.s",name,image)
        # The two System V stack arguments become the length and dispatch
        # pointer. The oldest helper ignores the last argument.
        assembly += [".p2align 6",".global "+name,".hidden "+name,name+":",
                     "mov r10,[rsp+8]","mov r11,[rsp+16]",f'.incbin "{name}.bin"']
    (work/"helpers.s").write_text("\n".join(assembly)+"\n")
    command(work,"gcc",*FLAGS,ROOT/"lex_batch.c","helpers.s","-o","batch.so")
    libc = next(Path(s.split()[-1]) for s in Path("/proc/self/maps").read_text().splitlines()
                if s.endswith("/libc.so.6"))
    tools = {name:digest(Path(shutil.which(name)).read_bytes()) for name in ("gcc","as","objcopy","ld")}
    return dict(helpers=helpers,harness=digest((work/"batch.so").read_bytes()),tools=tools,
                libc=digest(libc.read_bytes()))


def validate(record,pins,revision=REVISION, *, fresh=False):
    require(canonical(record["plan"])==canonical(plan(revision, fresh=fresh)),"comparison plan changed")
    require(canonical(record["build"])==canonical(pins),"different comparison binaries")
    host = record["host"]
    require(host["os"]=="Linux" and host["machine"]=="x86_64" and
            host["libc"][0]=="glibc" and host["libc"][1] and host["cpu"] and host["kernel"]
            and host["affinity"] and host["clock"]["monotonic"] is True,"wrong platform")
    roster = json.loads((ROOT/f"history/{revision}-images.json").read_bytes())["images"]["process"]
    for name in PROGRAMS[:2]:
        require(pins["helpers"][name]["elf"]==roster[name]["sha256"],"unrecognized comparison image")
    pairs = {}
    for row,(block,n,pos,i,j,order) in zip(record["rows"],schedule(),strict=True):
        require(canonical(row[:5])==canonical([block,n,pos,i,j]) and len(row)==6,"order or offsets")
        _,_,calls,expected = fixture(n,pos)
        times = {}
        for name,(label,elapsed,done,result) in zip(order,row[5],strict=True):
            require(label==name and type(elapsed) is int and elapsed>0 and
                    type(done) is int and done==calls and
                    type(result) is int and result==(expected if block%2==0 else -expected),
                    "failed comparison batch")
            times[name] = elapsed/calls
        if block<0:
            continue
        for peer in PROGRAMS[1:]:
            first = "candidate" if order.index("Kern")<order.index(peer) else "baseline"
            pairs.setdefault(f"{n}/{pos}/{peer}",[]).append(dict(block=str(block),first=first,
                candidate_ok=True,baseline_ok=True,candidate=times["Kern"],baseline=times[peer]))
    require(len(pairs)==2*len(CASES) and all(len(v)==BLOCKS for v in pairs.values()),"incomplete pairs")
    return pairs


def collect(work):
    work.mkdir(parents=True)
    report = dict(plan=plan(fresh=True),host=compare.host(),build=build(work),rows=[])
    fn = ctypes.CDLL(str(work/"batch.so")).batch
    word,ptr = ctypes.c_uint64,ctypes.c_void_p
    fn.argtypes = [word,ptr,word,ptr,word,word,word,ctypes.c_int64]
    fn.restype = word
    memory = [ctypes.create_string_buffer(max(LENGTHS)+128) for _ in range(2)]
    left,right = [(ctypes.addressof(m)+63)&~63 for m in memory]
    for block,n,pos,i,j,order in schedule():
        a,b,calls,expected = fixture(n,pos)
        if block%2:
            a,b,expected = b,a,-expected
        trials = []
        for name in order:
            ctypes.memmove(left+i,a,n)
            ctypes.memmove(right+j,b,n)
            args = PROGRAMS.index(name),left,i,right,j,n,calls,expected
            start = time.monotonic_ns()
            done = fn(*args)
            elapsed = time.monotonic_ns()-start
            require(done==calls and ctypes.string_at(left+i,n)==a and ctypes.string_at(right+j,n)==b,
                    "wrong result or modified input")
            trials.append([name,elapsed,done,expected])
        report["rows"].append([block,n,pos,i,j,trials])
    require(report["host"]==compare.host(),"host changed")
    pairs = validate(report,report["build"],fresh=True)
    raw = gzip.compress(canonical(report),mtime=0)
    (work/RAW).write_bytes(raw)
    (work/SUMMARY).write_text(json.dumps(compare.estimates(pairs,raw),indent=2,allow_nan=False)+"\n")
    (work/PINS.name).write_text(json.dumps(report["build"],indent=2)+"\n")


def replay(directory=BENCH,revision=REVISION):
    require(revision in ("lex",REVISION),"unknown comparison trial")
    data = (directory/f"{revision}-batch.json.gz").read_bytes()
    record = json.loads(gzip.decompress(data))
    pins = json.loads(((ROOT/"history" if directory==BENCH else directory)/f"{revision}-batch.json").read_bytes())
    table = json.loads((directory/f"{revision}-batch-intervals.json").read_bytes())
    fresh = directory.resolve() != BENCH and compare.live_collector(record["plan"]["sources"])
    pairs = validate(record,pins,revision,fresh=fresh)
    require(canonical(table)==canonical(compare.estimates(pairs,data)),"bad comparison estimates")
    return record,table


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--out",type=Path)
    mode.add_argument("--rebuild",action="store_true")
    parser.add_argument("--lex",action="store_const",const="lex",default=REVISION,dest="revision",
                        help="replay the first vector comparison study")
    args = parser.parse_args()
    if args.out and args.revision!=REVISION:
        parser.error("archived revisions are for replay only")
    if args.out:
        collect(args.out.resolve())
    record,table = replay(args.out or BENCH,args.revision)
    if args.rebuild:
        with tempfile.TemporaryDirectory() as tmp:
            require(build(Path(tmp),args.revision)==record["build"],"comparison build is different")
    print(len(record["rows"])*len(PROGRAMS),"batches including warmups,",table["family_size"],"unscored comparisons")
