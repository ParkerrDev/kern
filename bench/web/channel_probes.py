"""Isolate changes to a weighted sum of three clamped channels."""
import argparse
import json
import re

from build import SRC, OUT, run
from counter_memory import identity
from records import body
import pair_runs as r
from pair_probes import reassemble
import triple_build as previous

BASE = "c4d505b38b692c7e5589d144bc89ed60a5d7e6cc"
HERE = OUT/"channel-dots"
OLD = SRC/"history/word-triples"
KEY = "intensity"
TRIALS = ("probes","again")
CANDIDATES = ("Const","Hoist","Stream","StreamConst","Dot","DotConst","DotAdd")
NAMES = ("Original",*CANDIDATES,*previous.EXTRA,"Copy","Reset")


def sources():
    return {**previous.sources(),**{k:identity((SRC/k).read_bytes()) for k in
            ("channel_probes.py","records.py","filter_build.py","bench.py")}}


def splat(n,wide=False):
    if wide:
        return "v128.const i32x4 "+" ".join([str(n)]*4)
    return f"i32.const {n} i32x4.splat"


def weave(x,y):
    # The packed vector contains four RGB triples, then 1,0,1,0.
    return "local.get 3 local.get 3 i8x16.shuffle "+" ".join(
        str(v) for i in range(4) for v in (x+3*i,13,y+3*i if y<3 else y,13))


def dots(name):
    wide = name=="DotConst"
    extra = name=="DotAdd"
    # Narrowing consumes four words. A 32-bit splat of 1 produces four
    # ones, so keep that failed seed only for the negative test.
    seed = "i64.const 1 i64x2.splat"
    if wide:
        seed = "v128.const i32x4 1 0 1 0"
    if extra or name=="DotBadSeed":
        seed = splat(0 if extra else 1)
    code = f"""
        local.get 1 v128.load align=4 local.get 1 v128.load offset=16 align=4
        i16x8.narrow_i32x4_s
        local.get 1 v128.load offset=32 align=4 {seed}
        i16x8.narrow_i32x4_s i8x16.narrow_i16x8_u local.set 3
        local.get 2
        {weave(0,1)} {splat(77+(150<<16),wide)} i32x4.dot_i16x8_s
        {weave(2,12)} {splat(29 if extra else 29+(128<<16),wide)} i32x4.dot_i16x8_s
        i32x4.add
    """
    if extra:
        code += splat(128)+" i32x4.add "
    return code+" i32.const 8 i32x4.shr_u\n"


def stream(old,wide):
    pieces = re.findall(r"local.get 1\s+v128.load[^\n]+\s+local.get 1\s+v128.load[^\n]+\s+i8x16.shuffle[^\n]+",old)
    if len(pieces)!=3:
        raise ValueError("Changed load order")
    code = "local.get 2\n"
    for i,w in enumerate((77,150,29)):
        lo = "local.get 6" if i else splat(0,wide)+" local.tee 6"
        hi = "local.get 9" if i else splat(255,wide)+" local.tee 9"
        code += f"{pieces[i]} {lo} i32x4.max_s {hi} i32x4.min_s {splat(w,wide)} i32x4.mul\n"
        if i:
            code += "i32x4.add\n"
    return code+splat(128,wide)+" i32x4.add i32.const 8 i32x4.shr_u\n"


def rewrite(wat,name):
    idx = int(re.search(r'\(export "map[.]intensity" \(func (\d+)\)\)',wat)[1])
    old = body(wat,idx)[5:]
    start = old.index("local.get 1\n",old.index("br_if 1"))
    end = old.index("v128.store",start)
    mid = old[start:end]
    if name=="Const":
        mid = re.sub(r"i32.const (\d+)\s+i32x4.splat",lambda m:splat(int(m[1]),True),mid)
    if name=="Hoist":
        blocks = re.findall(r"i32.const \d+\s+i32x4.splat\s+local.set \d+\n",mid)
        if len(blocks)!=6:
            raise ValueError("Changed literals")
        for block in blocks:
            mid = mid.replace(block,"")
    if name.startswith("Stream"):
        mid = stream(mid,name=="StreamConst")
    if name.startswith("Dot"):
        mid = dots(name)
    new = old[:start]+mid+old[end:]
    if name=="Hoist":
        new = new.replace("block ","".join(blocks)+"block ",1)
    if wat.count(old)!=1 or new==old:
        raise ValueError("Missed probe "+name)
    return wat.replace(old,new)


def original(folder):
    raw = r.library(folder/"Original.wasm",HERE/BASE[:7])
    if identity(raw)["sha256"]!=json.loads((OLD/"builds.json").read_text())["modules"]["Slop"]["sha256"]:
        raise ValueError("Changed c4d505b")
    return raw


def variants():
    folder = HERE/"variants"
    folder.mkdir(parents=True,exist_ok=True)
    base = original(folder)
    wat = run("wasm2wat",folder/"Original.wasm")
    if reassemble(folder/"Roundtrip.wasm",wat)!=base:
        raise ValueError("WAT round trip changed the file")
    files = {}
    old = json.loads((OLD/"builds.json").read_text())["modules"]
    for name in NAMES:
        raw,where,export = base,0,"map."+KEY
        path = folder/(name+".wasm")
        if name in CANDIDATES:
            raw = reassemble(path,rewrite(wat,name))
        if name in previous.EXTRA:
            export = previous.build_c(folder,name)[KEY]
            raw,where = path.read_bytes(),131072
            if identity(raw)["sha256"]!=old[name]["sha256"]:
                raise ValueError("Changed C comparison")
        files[name] = dict(wasm=raw,base=where,exports={KEY:export})
    if len({x["wasm"] for x in files.values()})!=len(files)-2:
        raise ValueError("Duplicate probe")
    return files


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    files = variants()
    if args.cpu is not None:
        for tag in TRIALS:
            folder = HERE/tag
            folder.mkdir(exist_ok=True)
            r.study(folder,args.cpu,{KEY:3},files,sources())
