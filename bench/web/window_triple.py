"""Measure direct three-reading updates and SIMD packing together and apart."""
import argparse
from functools import partial

from build import SRC,OUT,run
from counter_memory import identity
from pair_report import read
import window_pairs_runs as prev
import window_dual as base
import window_gated as gate
from window_dual import hit,old,r,w,replace

HERE = OUT/"window-triples"
HISTORY = SRC/"history/window-pairs"
BASE = "d229168e20b394a82945118c125e297d8b9d3074"
NAMES = ("Prior","Triple","Packed","Mix")
ENGINES = ("node","webkit")
KEYS = ("dense","triplets","spray","twins","salt","mist","shower","couple","gaps","steps","scattered","switch","valid","rotate")


def sources():
    path = SRC/"window_triple.py"
    return {**prev.sources(0),str(path):identity(path.read_bytes())}


def original(word):
    folder = HERE/word
    folder.mkdir(parents=True,exist_ok=True)
    data = (prev.HERE/word/"Slop.wasm").read_bytes()
    if identity(data)["sha256"]!=read(HISTORY/"builds.json")[word]["modules"]["Slop"]["sha256"]:
        raise ValueError("Changed paired update control")
    path = folder/"Prior.wasm"
    path.write_bytes(data)
    return run("wasm2wat",path)


def emit(word,name,text):
    path = HERE/word/(name+".source.wat")
    dest = path.with_name(name+".wasm")
    path.write_text(text)
    run("wat2wasm",path,"-o",dest)
    run("wasm-validate",dest)


def packed(word):
    text = ""
    for offset in range(0,old.WIDTHS[word]*8,16):
        text += base.fold.combined(word,16,offset)
        if offset%32:
            text += "i16x8.narrow_i32x4_s\n"
    if word=="i64":
        text += "i8x16.narrow_i16x8_s\n"
    return text+"i16x8.bitmask\n"


def triple(code,word):
    size = old.WIDTHS[word]*8
    last = base.read_at(word,"i32.const 31 local.get 11 i32.clz i32.sub")
    middle = base.read_at(word,"local.get 11 local.get 11 i32.const 1 i32.sub i32.and i32.ctz")
    do_last = last+hit.fill(word,size)+base.update(word,True)
    two = "local.get 11 i32.popcnt i32.const 2 i32."
    code = replace(code,two+"gt_u","local.get 11 i32.popcnt i32.const 3 i32.gt_u")
    return replace(code,two+"eq if\n"+do_last,f"""local.get 11 i32.popcnt i32.const 1 i32.gt_u if
local.get 11 i32.popcnt i32.const 3 i32.eq if
{middle}{base.update(word,False)}{do_last}{word}.store 1
else
{do_last}end
""")


def scan(word,name):
    code = gate.gated(word,"Gate")
    if name in ("Triple","Mix"):
        code = triple(code,word)
    if name in ("Packed","Mix"):
        code = replace(code,hit.bits(word,old.WIDTHS[word]*8),packed(word))
    return code


def build(word):
    text = original(word)
    for name in NAMES[1:]:
        emit(word,name,base.replace_scan(text,scan(word,name)))


def study(word,cpu,tag,names,keys,fingerprint,engines=ENGINES):
    dest = HERE/word/tag
    dest.mkdir()
    files = {name:dict(wasm=(HERE/word/(name+".wasm")).read_bytes(),base=0,exports=w.symbols(name,{}))
             for name in names}
    r.harness = partial(prev.driver,0)
    r.ROWS,r.PASSES,r.ENGINES = old.ROWS,1,engines
    r.study(dest,cpu,dict.fromkeys(keys,old.WIDTHS[word]),files,fingerprint)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            study(word,args.cpu,"triple",NAMES,KEYS,sources())
