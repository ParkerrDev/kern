"""Compare direct updates of two lanes with a loop over the matching bits."""
import argparse
from functools import partial

from build import SRC,OUT,run
from counter_memory import identity
from pair_report import read
import window_sparse_runs as prev
from window_sparse_runs import old,r,w,replace

BASE = "173575b0b4babe525f128b5ed1bf3fb3ad6116f8"
HERE = OUT/"window-pairs"
HISTORY = SRC/"history/window-sparse"
NAMES = ("Prior","Double","Early","Keep")
ENGINES = ("node","webkit")
KEYS = ("spray","twins","salt","couple","gaps","dense","steps","scattered","short","switch","valid","irregular","rotate")


def sources():
    f = SRC/"window_dual.py"
    return {**prev.sources(0),str(f):identity(f.read_bytes())}


def original(word):
    folder = HERE/word
    folder.mkdir(parents=True,exist_ok=True)
    data = (prev.HERE/word/"Slop.wasm").read_bytes()
    if identity(data)["sha256"]!=read(HISTORY/"builds.json")[word]["modules"]["Slop"]["sha256"]:
        raise ValueError("Changed SIMD control")
    path = folder/"Prior.wasm"
    path.write_bytes(data)
    return run("wasm2wat",path)


hit = prev.nest.hit
fold = hit.prev.blocks.fold


def update(word,write):
    extend = "i64.extend_i32_s" if word=="i32" else ""
    wrap = "i32.wrap_i64" if word=="i32" else ""
    # The caller leaves the output address on the stack. The first
    # update of a pair also retains its result until after the fill.
    store = word+".store 1" if write else ""
    return f"""local.get 17 i64.load offset=80 align=1 local.set 4
local.get 17 local.get 3 {extend} local.tee 5 i64.store offset=80 align=1
local.get 9 local.get 5 local.get 4 i64.sub i64.add local.tee 9 {wrap} {store}
local.get 17 i32.const 8 i32.add i32.const 504 i32.and local.set 17
"""


def read_at(word,which):
    shift = 2 if word=="i32" else 3
    return f"""local.get 1 {which} i32.const {shift} i32.shl i32.add local.tee 16
{word}.load 1 local.set 3 local.get 16
"""


def pair(word):
    first = read_at(word,"local.get 11 i32.ctz")
    last = read_at(word,"i32.const 31 local.get 11 i32.clz i32.sub")
    return f"""local.get 11 i32.popcnt i32.const 1 i32.gt_u if
local.get 11 i32.popcnt i32.const 2 i32.ne br_if 2
{first}{update(word,False)}
{last}{hit.fill(word,32)}{update(word,True)}{word}.store 1
else
{hit.hit(word,32)}
end
"""


def keep(word):
    # Write rejection values everywhere except in valid lanes. Visit
    # the remaining bits in order, clearing the lowest bit each time.
    code = "local.get 11 i32.popcnt i32.const 3 i32.gt_u br_if 1\n"
    for offset in (0,16):
        test = fold.combined(word,16,offset)
        code += f"""local.get 1 local.get 1 v128.load 1 offset={offset}
i32.const -1 i32x4.splat {test}v128.bitselect v128.store 1 offset={offset}
"""
    return code+f"""loop
{read_at(word,"local.get 11 i32.ctz")}{update(word,True)}
local.get 11 local.get 11 i32.const 1 i32.sub i32.and local.tee 11 br_if 0
end
"""


def replace_scan(text,code):
    start = text.index("                block  ;; label = @7")
    end = text.index("                local.get 12\n                local.get 1\n                local.get 16",start)
    return text[:start]+code+text[end:]


def scan(word,action,early=False,size=32):
    test = fold.combined(word,size)+"v128.any_true"
    select = hit.bits(word,size)+"local.set 11"
    if early:
        test,select = hit.bits(word,size)+"local.tee 11",""
    return f"""block loop block loop
local.get 1 i32.const {size} i32.add local.get 2 i32.gt_u br_if 3
{test} br_if 1
{hit.fill(word,size)}
local.get 1 i32.const {size} i32.add local.tee 1 local.get 2 i32.lt_u br_if 0 br 6
end end
{select}
{action}
local.get 1 i32.const {size} i32.add local.tee 1 local.get 2 i32.lt_u br_if 0 br 4
end end
local.get 1 i32.const {size} i32.add
"""


def change(text,word,name):
    action = keep(word) if name=="Keep" else pair(word)
    return replace_scan(text,scan(word,action,name=="Early"))


def emit(word,name,text):
    path = HERE/word/(name+".source.wat")
    dest = path.with_name(name+".wasm")
    path.write_text(text)
    run("wat2wasm",path,"-o",dest)
    run("wasm-validate",dest)


def build(word):
    text = original(word)
    for name in NAMES[1:]:
        emit(word,name,change(text,word,name))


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
            study(word,args.cpu,"dual",NAMES,KEYS,sources())
