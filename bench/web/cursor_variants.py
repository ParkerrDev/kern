"""Isolate the cost of scaling, unrolling and retrying the mixed loop."""
import argparse
from build import SRC,run
from counter_memory import identity
import cursor_probes as p
from cursor_probes import HERE,old,r,w,variants

VARIANTS = ("Slot","Scaled","Single","Long","Short")
NAMES = ("Both",*VARIANTS,"C select","Both B")
KEYS = ("valid","scattered","edges","burst")
ENGINES = ("node","chromium")


def sources():
    path = SRC/"cursor_variants.py"
    return {**p.sources(),str(path):identity(path.read_bytes())}


def mixed(word,i,slot):
    width = old.WIDTHS[word]
    addr = "local.get 17"+(" i32.const 8 i32.mul" if slot else "")
    step = "local.get 16"+("" if slot else " i32.const 3 i32.shl")
    ext = " i64.extend_i32_s" if width==4 else ""
    wrap = " i32.wrap_i64" if width==4 else ""
    return f"""
    {addr} {p.loads(word)[i]} local.tee 3 {ext}
    {addr} i64.load offset=80 align=1 local.tee 4
    local.get 3 {ext} i64.const 65535 i64.le_u local.tee 16
    select local.tee 5 i64.store offset=80 align=1
    local.get 1 local.get 9 local.get 5 local.get 4 i64.sub i64.add local.tee 9
    {wrap} {word}.const -1 local.get 16 select {word}.store 1 offset={i*width}
    local.get 17 {step} i32.add i32.const {63 if slot else 504} i32.and local.set 17
    """


def rewrite(text,word,name):
    width = old.WIDTHS[word]
    count = 1 if name=="Single" else 4
    slot = name=="Slot"
    text = text.replace(" i32)\n    global.get 5"," i32 i32)\n    global.get 5",1)
    start = text.index("loop  ;; label = @6")
    stop = text.index("          end\n        else\n          i32.const 0\n",start)
    before = text[:start]
    if name in ("Long","Short"):
        limit = (1024 if name=="Long" else 64)*width-1
        before = before.replace(f"i32.const {256*width-1} i32.or",f"i32.const {limit} i32.or")
    begin = "" if slot else "i32.const 3 i32.shl"
    end = "" if slot else "i32.const 3 i32.shr_u"
    rows = "".join(mixed(word,i,slot) for i in range(count))
    return before+f"""
    local.get 8 i32.wrap_i64 {begin} local.set 17
    loop {rows}
      local.get 1 i32.const {count*width} i32.add local.tee 1 local.get 12 i32.lt_u br_if 0
    end
    local.get 17 {end} i64.extend_i32_u local.set 8
    """+text[stop:]


def build(word):
    folder = HERE/word
    wat = (folder/"Both.source.wat").read_text()
    for name in VARIANTS:
        path = folder/(name+".source.wat")
        path.write_text(rewrite(wat,word,name))
        run("wat2wasm",path,"-o",folder/(name+".wasm"))


def study(word,cpu):
    folder = HERE/word
    files = {}
    for name in NAMES:
        key = name.removesuffix(" B")
        path = folder/(key+".wasm")
        files[name] = dict(wasm=path.read_bytes(),base=131072 if key in w.PEERS else 0,exports=w.symbols(key,{}))
    dest = folder/"variants"
    dest.mkdir()
    r.harness = variants.driver
    r.ROWS,r.PASSES,r.ENGINES = old.ROWS,1,ENGINES
    r.study(dest,cpu,dict.fromkeys(KEYS,old.WIDTHS[word]),files,sources())


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            study(word,args.cpu)
