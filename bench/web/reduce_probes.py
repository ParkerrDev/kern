"""Measure vector reductions in Slop's checked counter for lengths of at least 256."""
import argparse
import json
import os

from build import OUT,SRC
from counter_memory import identity
from long_probes import canonical
import scan_probes as p

BASE = "1bcd636027a8c30d87212d3fd3dd9462d11a2732"
HERE = OUT / "reduction"
OLD = HERE / BASE[:7]
ARCHIVE = SRC / "history/inline-blocks/compiled/builds.json"
NAMES = ("Prior","Words","Join","Both","Half","Product","Direct","Copy")
MODES = {"block":(0,128),"even":(0,256),"triple":(0,384),"prefix":(127,512),
         "large":(127,1024),"double":(127,256)}
ROUNDS = 7
SUM = """local.get 9 local.get 10 i8x16.add local.get 11 local.get 12 i8x16.add
    i8x16.add i16x8.extadd_pairwise_i8x16_u"""
END = "local.get 6 local.get 7 i32.sub local.tee 6 i32.const 128 i32.ge_u br_if 0 end"


def sources():
    return {**p.sources(),**{n:identity((SRC/n).read_bytes()) for n in ("long_probes.py","reduce_probes.py")}}


def split(leaf):
    head,body = leaf.split("    loop  ;; label = @1",1)
    loop,body = body.split("      local.get 9\n      local.get 10\n      i8x16.add",1)
    vector,body = body.split("    local.get 13\n    i32x4.extract_lane 0",1)
    lanes,tail = body.split("    block  ;; label = @1",1)
    return (head,"loop "+loop,"local.get 9 local.get 10 i8x16.add "+vector,
            "local.get 13 i32x4.extract_lane 0 "+lanes,"block "+tail)


def fold64(local):
    # Each half is a pair of u32 counts. The whole sum fits in u32.
    return f"""local.get {local} i64x2.extract_lane 0 local.get {local} i64x2.extract_lane 1
        i64.add local.tee 0 local.get 0 i64.const 32 i64.shr_u i64.add
        i32.wrap_i64 local.get 8 i32.add local.set 8 """


def change(leaf,name):
    if name in ("Prior","Copy"):
        return leaf
    head,loop,vector,lanes,tail = split(leaf)
    if name in ("Words","Both"):
        lanes = fold64(13)
    if name in ("Join","Both","Half","Product","Direct"):
        # With at most 31 groups of 8 vectors, all four counters
        # together fit in a byte. Widen the combined counts once per chunk.
        loop = loop.replace("8064","3968")
        vector = SUM+" i32x4.extadd_pairwise_i16x8_s local.get 13 i32x4.add local.set 13 "+END
        if name=="Half":
            loop = loop.replace("local.get 11","local.get 9").replace("local.set 11","local.set 9")
            loop = loop.replace("local.get 12","local.get 10").replace("local.set 12","local.set 10")
        if name=="Product":
            vector = SUM+""" local.tee 13 i64x2.extract_lane 0 local.get 13 i64x2.extract_lane 1
                i64.add i64.const 0x0001000100010001 i64.mul i64.const 48 i64.shr_u
                i32.wrap_i64 local.get 8 i32.add local.set 8 """+END
            lanes = ""
        if name=="Direct":
            vector = SUM+" i32x4.extadd_pairwise_i16x8_s local.set 13 "+fold64(13)+END
            lanes = ""
    elif name!="Words":
        raise ValueError(name)
    return " ".join((head,loop,vector,lanes,tail))


def build(folder,names,transform):
    folder.mkdir(parents=True,exist_ok=True)
    saved,p.HERE = p.HERE,folder
    try:
        batch,leaf = p.compile_slop(OLD,"baseline")
        files,specs = {},{}
        for name in names:
            code = canonical(folder,name,transform(leaf,name))
            files[name],specs[name],result = p.slop(name,batch,code)
            if batch!=result:
                raise ValueError("Changed caller")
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
