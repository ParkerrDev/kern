"""Compare checked branches with conditional replacements in the cold loop."""
import argparse
from pathlib import Path

from build import OUT,SRC,run
from counter_memory import identity
import pair_runs as r
import rolling_runs as old

BASE = "2932f27ef8ae13854e77814af4ee97053088f504"
HERE = OUT/"window"
PROBES = ("Select","Delta","Mask","Four")
NAMES = ("Prior",*PROBES,"C","Prior B","Select B")
KEYS = ("edges","scattered")


def sources():
    file = SRC/"window_probes.py"
    return {**old.sources(),str(file):identity(file.read_bytes())}


def row(word,width,name,offset):
    load = f"local.get 1 {word}.load 1 offset={offset}"
    extend = " i64.extend_i32_s" if width==4 else ""
    wrap = " i32.wrap_i64" if width==4 else ""
    index = "local.get 8 i32.wrap_i64 i32.const 8 i32.mul"
    value = "local.get 3"+extend
    select = f"{value} local.get 4 local.get 13 select"
    advance = "local.get 8 local.get 13 i64.extend_i32_u i64.add i64.const 63 i64.and"
    if name=="Select":
        advance = "local.get 8 i64.const 1 i64.add i64.const 63 i64.and local.get 8 local.get 13 select"
    delta = "local.get 5 local.get 4 i64.sub"
    if name=="Delta":
        delta = f"{value} local.get 4 i64.sub i64.const 0 local.get 13 select"
    return f"""
    {load} local.tee 3 {extend} i64.const 65535 i64.le_u local.set 13
    {index} i64.load offset=80 align=1 local.set 4
    {index} {select} local.tee 5 i64.store offset=80 align=1
    local.get 9 {delta} i64.add local.set 9
    {advance} local.set 8
    local.get 1 local.get 9 {wrap} {word}.const -1 local.get 13 select {word}.store 1 offset={offset}
"""


def rewrite(wat,word,name):
    width = old.WIDTHS[word]
    a = wat.index("          loop  ;; label = @4\n",wat.index("  (func (;6;)"))
    start = wat.index("\n",a)+1
    stop = wat.index("            local.get 1\n            local.get 12",start)
    if wat[start:stop].count(word+".store 1\n")!=4:
        raise ValueError("Expected four checked steps")
    count = 4 if name=="Four" else 1
    changed = "".join(row(word,width,name,i*width) for i in range(count))
    changed += f"local.get 1 i32.const {width*count} i32.add local.set 1\n"
    before = wat[:start]
    if before.count(" i32 i32)\n    global.get 5")!=1:
        raise ValueError("Unexpected local layout")
    return before.replace(" i32 i32)\n    global.get 5"," i32 i32 i32)\n    global.get 5")+changed+wat[stop:]


def build(word):
    folder = HERE/word
    folder.mkdir(exist_ok=True,parents=True)
    old.library(HERE/BASE[:7],word,folder/"Prior.wasm")
    for name in ("C","Zig"):
        (folder/(name+".wasm")).write_bytes((old.HERE/word/(name+".wasm")).read_bytes())
    wat = run("wasm2wat",folder/"Prior.wasm")
    for name in PROBES:
        path = folder/(name+".source.wat")
        path.write_text(rewrite(wat,word,name))
        run("wat2wasm",path,"-o",folder/(name+".wasm"))


def study(word,cpu):
    folder = HERE/word
    files = {}
    for name in NAMES:
        path = folder/(name.removesuffix(" B")+".wasm")
        files[name] = dict(wasm=path.read_bytes(),base=131072 if name=="C" else 0,exports=old.symbols(name,{}))
    dest = folder/"probes"
    dest.mkdir()
    r.harness = lambda:(SRC/"rolling.js").read_text()
    r.ROWS,r.PASSES = old.ROWS,1
    r.study(dest,cpu,dict.fromkeys(KEYS,old.WIDTHS[word]),files,sources())


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            study(word,args.cpu)
