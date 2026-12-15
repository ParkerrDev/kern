"""Avoid checking the expiration time on every isolated mixed group."""
import argparse
from build import SRC
from counter_memory import identity
import window_span_bands as bands
from window_span_bands import packed,p,old,HERE,prev

FORMS = ("Low","High","Bare","Split")
NAMES = ("Prior","Repeat",*FORMS,"Zig","Prior B")
KEYS = ("irregular","sparse","islands","switch","valid","short","intervals","bands")
ENGINES = bands.ENGINES


def sources():
    path = SRC/"window_span_tags.py"
    return {**bands.sources(),str(path):identity(path.read_bytes())}


def rewrite(text,word,name):
    width = old.WIDTHS[word]
    head,_,tail = p.limits(text)
    head = p.replace(head,"local.set 17\n      loop","local.set 17 i64.const 0 local.set 8\n      loop")
    mark = "local.get 8 i32.wrap_i64"
    age = "local.get 8 i64.const 32 i64.shr_u i32.wrap_i64"
    merge = "local.get 8 i64.const -4294967296 i64.and i64.or"
    shift = "i64.const 32 i64.shl"
    if name=="High":
        mark,age = age,mark
        merge = "i64.const 32 i64.shl local.get 8 i32.wrap_i64 i64.extend_i32_u i64.or"
        shift = ""
    # On a first miss, retain the deadline while recording the next group.
    first = f"local.get 1 i32.const {4*width} i32.add local.tee 12 i32.const 1 i32.add i64.extend_i32_u"
    full = first+f" {merge} local.set 8 local.get 12"
    # The first two cases use only the marker. Read the expiration only
    # after seeing a second consecutive inconclusive test.
    longer = f"""
        local.get 1 i32.const {width*2048-1} i32.const {width*256-1}
        local.get 1 {age} i32.lt_u select i32.or i32.const 1 i32.add
        local.tee 12 i32.const {width*2048} i32.add i64.extend_i32_u {shift}
        local.set 8 local.get 12"""
    small = f"""
        local.get 1 i32.const {width*16-1} i32.or i32.const 1 i32.add
        local.tee 12 i32.const 2 i32.add i64.extend_i32_u {merge} local.set 8 local.get 12"""
    repeated = f"""
        {mark} local.get 1 i32.const 1 i32.add i32.eq
        local.get 1 {age} i32.ge_u i32.and
        if (result i32) {small} else {longer} end"""
    if name=="Split":
        repeated = f"""
            local.get 1 {age} i32.lt_u
            if (result i32) i32.const {width*2048-1}
            else {mark} local.get 1 i32.const 1 i32.add i32.eq
              if (result i32) {small} local.set 12 br $done
              else i32.const {width*256-1} end
            end local.set 12
            local.get 1 local.get 12 i32.or i32.const 1 i32.add
            local.tee 12 i32.const {width*2048} i32.add i64.extend_i32_u {shift}
            local.set 8 local.get 12"""
        repeated = f"block $done {repeated} local.set 12 end local.get 12"
    result = f"{mark} local.get 1 i32.le_u if (result i32) {full} else {repeated} end"
    if name=="Bare":
        result = f"""local.get 8 local.get 1 i64.extend_i32_u i64.le_u
            if (result i32) {first} local.set 8 local.get 12 else {result} end"""
    return head+result+"\n"+tail


def build(word):
    prev.p.emit(HERE/word,word,FORMS,rewrite)


def study(word,cpu):
    files = {}
    for name in NAMES:
        key = name.removesuffix(" B")
        path = HERE/word/(key+".wasm")
        files[name] = dict(wasm=path.read_bytes(),base=131072 if key in prev.PEERS else 0,
                           exports=p.w.symbols(key,{}))
    dest = HERE/word/"tags"
    dest.mkdir()
    p.r.harness = bands.driver
    p.r.ROWS,p.r.PASSES,p.r.ENGINES = old.ROWS,1,ENGINES
    p.r.study(dest,cpu,dict.fromkeys(KEYS,old.WIDTHS[word]),files,sources())


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            study(word,args.cpu)
