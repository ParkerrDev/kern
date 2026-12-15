"""Test longer runs of checked, in-place vector counts on the previous Slop loop."""
import argparse
import json
import os

from build import OUT, SRC
from counter_memory import identity
import scan_probes as p

BASE = "bac82b84b175a1ac84a01f880ca10c4b6e685b7d"
HERE = OUT / "inline-blocks"
OLD = HERE / BASE[:7]
ARCHIVE = SRC / "history/long-count/compiled/builds.json"
NAMES = ("Prior","Eight","Twelve","Fifteen","Fork","Peel","Bands","Copy")
MODES = {"block":(0,128),"middle":(127,128),"edge":(31,112),
         "mixed":(127,0),"aligned":(0,64),"double":(127,256)}
ROUNDS = 7
LENGTH = "local.get 9"
SMALL = "local.get 9 i32.wrap_i64 i32.const 127 i32.and"
HEAD = "i64.const 112\n        i64.ge_u"
START = "block (result i32)  ;; label = @4"
STOP = "end\n        local.set 5\n        local.get 7"


def sources():
    return {**p.sources(), "block_probes.py":identity((SRC/"block_probes.py").read_bytes())}


def mask(offset):
    return (f"local.get 4 i32.wrap_i64 v128.load offset={80+offset} align=1 "
            "local.get 10 i32.wrap_i64 i8x16.splat i8x16.eq i8x16.bitmask i32.popcnt")


def chain(start,stop,first,small=False):
    words = []
    for offset in range(start,stop,16):
        if offset>=first:
            test = f"{SMALL} i32.const {offset+16} i32.lt_u" if small else (
                f"{LENGTH} i64.const {offset+16} i64.lt_u")
            words.append(test+" br_if 0")
        words.append(mask(offset))
        if offset or not first:
            words.append("i32.add")
    return " ".join(words)


def suffix(n=LENGTH):
    return f"""{LENGTH} i32.wrap_i64 i32.const 15 i32.and i32.eqz br_if 0
        local.get 4 {n} i64.add i32.wrap_i64 v128.load offset=64 align=1
        local.get 10 i32.wrap_i64 i8x16.splat i8x16.eq i8x16.bitmask
        i32.const 0 {LENGTH} i32.wrap_i64 i32.sub i32.const 15 i32.and
        i32.shr_u i32.popcnt i32.add end i64.extend_i32_u"""


def advance(step):
    return f"local.get 4 i64.const {step} i64.add local.set 4"


def vectors(name):
    limit = {"Eight":144,"Twelve":208}.get(name,256)
    full = "block (result i32) "
    if name in ("Eight","Twelve","Fifteen"):
        return limit, full*2+chain(0,limit-16,16)+" end "+suffix()
    test = f"{LENGTH} i64.const 128 i64.ge_u if (result i32)"
    if name=="Fork":
        a,b = (full+chain(0,stop,first)+" end" for stop,first in [(240,128),(112,16)])
        return limit,f"{full}{test} {a} else {b} end {suffix()}"
    if name=="Peel":
        start = f"{test} {chain(0,128,128)} {advance(128)} else i32.const 0 end"
        return limit, full*2+start+" "+chain(0,112,0,True)+" end "+suffix(LENGTH+" i64.const 127 i64.and")
    if name=="Bands":
        words = [full,"i32.const 0"]
        for step in (128,64,32,16):
            words.append(f"{LENGTH} i32.wrap_i64 i32.const {step} i32.and if (param i32) (result i32)")
            words.extend(mask(i)+" i32.add" for i in range(0,step,16))
            words.extend((advance(step),"end"))
        return limit, " ".join(words)+" "+suffix(LENGTH+" i64.const 15 i64.and")
    raise ValueError(name)


def replace(batch,limit,code):
    # The source proves start <= 15 and key <= 255. The 64-bit length
    # test is before narrowing. 15 + limit fits the 327600-byte buffer.
    if batch.count(HEAD)!=1 or batch.count(START)!=1 or batch.count(STOP)!=1:
        raise ValueError("Unexpected dispatch")
    prefix,rest = batch.split(START)
    tail = rest[rest.index(STOP):]
    return prefix.replace(HEAD,f"i64.const {limit-16} i64.ge_u")+code+" "+tail


def change(batch,name):
    return batch if name in ("Prior","Copy") else replace(batch,*vectors(name))


def build(folder,names,transform):
    folder.mkdir(parents=True,exist_ok=True)
    saved,p.HERE = p.HERE,folder
    try:
        batch, leaf = p.compile_slop(OLD,"baseline")
        files, specs = {}, {}
        for name in names:
            files[name], specs[name], _ = p.slop(name,transform(batch,name),leaf)
        expected = json.loads(ARCHIVE.read_text())["modules"]["Slop"]
        if specs["Prior"]!=specs["Copy"] or specs["Prior"]!=expected:
            raise ValueError("Changed baseline")
        if len(set(files.values()))!=len(names)-1:
            raise ValueError("Duplicate probe")
        return files,specs
    finally:
        p.HERE = saved


def variants():
    return build(HERE,NAMES,change)


def main(folder,create,fingerprint):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    files, specs = create()
    print(*files,flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        p.study(args.cpu,folder,files,specs,rounds=ROUNDS,modes=MODES,fingerprint=fingerprint)


if __name__=="__main__":
    main(HERE,variants,sources)
