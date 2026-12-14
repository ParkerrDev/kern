"""Repeated calls to the scan bytes in two frozen Kern images and system memchr."""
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

REVISION = "lanes"
LENGTHS = (64,4096,65536,1048576)
POSITIONS = ("early","last","absent")
PROGRAMS = ("Kern","Previous","libc")
SEED, BLOCKS, WARMUPS = 298419,30,3
BENCH = compare.BENCH
RAW, SUMMARY = "lanes-batch.json.gz","lanes-batch-intervals.json"
PINS = ROOT/"history/lanes-batch.json"
FLAGS = ["-std=c17","-O3","-Wall","-Wextra","-Werror","-fno-builtin-memchr",
         "-fPIC","-shared","-Wl,-z,noexecstack"]


@cache
def fixture(n,position):
    key = 165
    data = bytearray(shake_256(f"{SEED}/{n}".encode()).digest(n).replace(bytes([key]),b"\x00"))
    if position!="absent":
        data[3 if position=="early" else n-1] = key
    expected = data.find(bytes([key]))
    calls = 1<<18 if position=="early" else (1<<24)//n
    return bytes(data),key,calls,n if expected<0 else expected


def source(name,revision):
    if revision=="seek" and name in ("scan_batch.c","scan_batch.py"):
        return ROOT/"history/seek"/name
    return ROOT/name


def plan(revision=REVISION, *, fresh=False):
    require(not fresh or revision == REVISION, "cannot recollect a prior study")
    require(revision in ("seek",REVISION),"unknown scan trial")
    sources = ["scan_batch.c","scan_batch.py","compare.py","../stats/timings.py",f"history/{revision}-images.json"]
    archived = {"scan_batch.py": revision, "compare.py": "lex"}
    if revision == "seek":
        archived["scan_batch.c"] = revision
    cases = {}
    for n in LENGTHS:
        for pos in POSITIONS:
            data,key,calls,index = fixture(n,pos)
            cases[f"{n}/{pos}"] = dict(hash=digest(data),needle=key,calls=calls,index=index)
    return dict(**compare.MARKERS,blocks=BLOCKS,warmups=WARMUPS,seed=SEED,cases=cases,
                flags=FLAGS,programs=list(PROGRAMS),
                sources=compare.study_sources(sources, fresh, archived))


def schedule():
    rng = random.Random(SEED)
    cases = [(n,k) for n in LENGTHS for k in POSITIONS]
    for i in range(-WARMUPS,BLOCKS):
        for n,pos in rng.sample(cases,len(cases)):
            yield i,n,pos,rng.randrange(64),rng.sample(PROGRAMS,len(PROGRAMS))


def command(work,*args):
    subprocess.run(args,cwd=work,check=True,timeout=60)


def extract(work,source,name,program,*,single=False,private=False):
    text = source.read_text()
    begin = text.index(".macro tx_byte_range")
    end = text.index("tx_findbyte_end:",begin)
    (work/"scan.s").write_text(".intel_syntax noprefix\n.text\n"+text[begin:end])
    flags = ["--defsym","TX_SINGLE_SEARCH=1"] if single else []
    if private:
        flags += ["--defsym","TX_PRIVATE_CACHE=1"]
    command(work,"as","--64",*flags,"scan.s","-o","scan.o")
    command(work,"objcopy","-O","binary","-j",".text","scan.o",name+".bin")
    raw = (work/(name+".bin")).read_bytes()
    require(len(raw)>64 and program.count(raw)==1,"scan absent or duplicated in program")
    return dict(sha256=digest(raw),size=len(raw),elf=digest(program))


def build(work,revision=REVISION):
    arch = "native/task/runtime.s"
    prior = work/"prior"
    prior.mkdir()
    prior_compiler.restore(prior,**{images.PREVIOUS[revision]:True})
    compiler = images.PROJECT/"kern-cross"
    if images.CURRENT!=revision:
        compiler = work/"kern-cross"
        prior_compiler.build(compiler,cross=True,**{revision:True})
        current = work/"current"
        current.mkdir()
        prior_compiler.restore(current,**{revision:True})
    else:
        current = images.PROJECT
    pins = json.loads((ROOT/f"history/{revision}-images.json").read_bytes())
    helpers = {}
    assembly = [".text"]
    for name,base,label in (("current_scan",current,"Kern"),("previous_scan",prior,"Previous")):
        image = images.build(work,"process",label,revision=revision,compiler=compiler).read_bytes()
        require(digest(image)==pins["images"]["process"][label]["sha256"],"different ordinary image")
        helpers[label] = extract(work,base/arch,name,image)
        assembly += [".p2align 6",".global "+name,".hidden "+name,name+":",f'.incbin "{name}.bin"']
    (work/"helpers.s").write_text("\n".join(assembly)+"\n")
    command(work,"gcc",*FLAGS,source("scan_batch.c",revision),"helpers.s","-o","batch.so")
    libc = next(Path(s.split()[-1]) for s in Path("/proc/self/maps").read_text().splitlines()
                if s.endswith("/libc.so.6"))
    tools = {name:digest(Path(shutil.which(name)).read_bytes()) for name in ("gcc","as","objcopy","ld")}
    return dict(helpers=helpers,harness=digest((work/"batch.so").read_bytes()),tools=tools,
                libc=digest(libc.read_bytes()))


def validate(record,pins,revision=REVISION, *, fresh=False):
    require(canonical(record["plan"])==canonical(plan(revision, fresh=fresh)),"scan plan changed")
    require(canonical(record["build"])==canonical(pins),"different scan binaries")
    host = record["host"]
    require(host["os"]=="Linux" and host["machine"]=="x86_64" and
            host["libc"][0]=="glibc" and host["libc"][1] and host["cpu"] and host["kernel"]
            and host["affinity"] and host["clock"]["monotonic"] is True,"platform")
    images = json.loads((ROOT/f"history/{revision}-images.json").read_bytes())["images"]["process"]
    for label in PROGRAMS[:2]:
        require(pins["helpers"][label]["elf"]==images[label]["sha256"],"unrecognized scan image")
    pairs = {}
    for row,(i,n,pos,offset,order) in zip(record["rows"],schedule(),strict=True):
        require(canonical(row[:4])==canonical([i,n,pos,offset]) and len(row)==5,"batch order or offset")
        _,_,calls,index = fixture(n,pos)
        times = {}
        for name,(label,elapsed,completed,result) in zip(order,row[4],strict=True):
            require(label==name and type(elapsed) is int and elapsed>0 and
                    type(completed) is int and completed==calls and
                    type(result) is int and result==offset+index,"failed scan batch")
            times[name] = elapsed/calls
        if i<0:
            continue
        for peer in PROGRAMS[1:]:
            first = "candidate" if order.index("Kern")<order.index(peer) else "baseline"
            pairs.setdefault(f"{n}/{pos}/{peer}",[]).append(dict(block=str(i),first=first,
                candidate_ok=True,baseline_ok=True,candidate=times["Kern"],baseline=times[peer]))
    require(len(pairs)==24 and all(len(rows)==BLOCKS for rows in pairs.values()),"incomplete scans")
    return pairs


def collect(work):
    work.mkdir(parents=True)
    report = dict(plan=plan(fresh=True),host=compare.host(),build=build(work),rows=[])
    fn = ctypes.CDLL(str(work/"batch.so")).batch
    word = ctypes.c_uint64
    fn.argtypes = [word,ctypes.c_void_p,word,word,word,word,word]
    fn.restype = word
    memory = ctypes.create_string_buffer(max(LENGTHS)+128)
    base = (ctypes.addressof(memory)+63)&~63
    for i,n,pos,offset,order in schedule():
        data,needle,calls,index = fixture(n,pos)
        trials = []
        for name in order:
            ctypes.memmove(base+offset,data,n)
            args = PROGRAMS.index(name),base,offset,n,needle,calls,index+offset
            start = time.monotonic_ns()
            done = fn(*args)
            elapsed = time.monotonic_ns()-start
            require(done==calls and ctypes.string_at(base+offset,n)==data,"wrong reply or modified input")
            trials.append([name,elapsed,done,index+offset])
        report["rows"].append([i,n,pos,offset,trials])
    require(report["host"]==compare.host(),"host changed")
    pairs = validate(report,report["build"],fresh=True)
    raw = gzip.compress(canonical(report),mtime=0)
    (work/RAW).write_bytes(raw)
    (work/SUMMARY).write_text(json.dumps(compare.estimates(pairs,raw),indent=2,allow_nan=False)+"\n")
    (work/PINS.name).write_text(json.dumps(report["build"],indent=2)+"\n")


def replay(directory=BENCH,revision=REVISION):
    require(revision in ("seek",REVISION),"unknown scan trial")
    data = (directory/f"{revision}-batch.json.gz").read_bytes()
    record = json.loads(gzip.decompress(data))
    pins = json.loads(((ROOT/"history" if directory==BENCH else directory)/f"{revision}-batch.json").read_bytes())
    table = json.loads((directory/f"{revision}-batch-intervals.json").read_bytes())
    fresh = directory.resolve() != BENCH and compare.live_collector(record["plan"]["sources"])
    pairs = validate(record,pins,revision,fresh=fresh)
    require(canonical(table)==canonical(compare.estimates(pairs,data)),"bad scan estimates")
    return record,table


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--out",type=Path)
    mode.add_argument("--rebuild",action="store_true")
    parser.add_argument("--seek",action="store_const",const="seek",default=REVISION,dest="revision",
                        help="replay or rebuild the original grouped search comparison")
    args = parser.parse_args()
    if args.out and args.revision!=REVISION:
        parser.error("archived studies are replay only")
    if args.out:
        collect(args.out.resolve())
    record,table = replay(args.out or BENCH,args.revision)
    if args.rebuild:
        with tempfile.TemporaryDirectory() as tmp:
            require(build(Path(tmp),args.revision)==record["build"],"scan build is different")
    print(len(record["rows"])*len(PROGRAMS),"batches including warmups,",table["family_size"],"unscored comparisons")
