"""Test the cost of the cursor and private stores inside the individual loop."""
import argparse
from build import SRC
from counter_memory import identity
import window_span_probes as p
from window_span_probes import old,HERE,prev

VARIANTS = ("Loose","Sink","Delta","Result")
NAMES = ("Prior",*VARIANTS,"Stretch","Zig","Prior B")
KEYS = ("irregular","scattered","sparse","short","valid")
ENGINES = ("node","chromium")


def sources():
    file = SRC/"window_span_variants.py"
    return {**p.sources(),str(file):identity(file.read_bytes())}


def row(word,name,lane):
    width = old.WIDTHS[word]
    extend = "i64.extend_i32_s" if word=="i32" else ""
    wrap = "i32.wrap_i64" if word=="i32" else ""
    cell = "local.get 17"
    mask = "i32.const 504 i32.and"
    step = "local.get 17 local.get 16 i32.const 3 i32.shl i32.add"
    if name=="Loose" and lane:
        cell += " "+mask
    if name!="Loose" or lane==3:
        step += " "+mask
    value = f"local.get 3 {extend}"
    load = f"local.get 1 {word}.load 1 offset={width*lane} local.tee 3 {extend}"
    update = f"""
        {cell} {load} {cell} i64.load offset=80 align=1 local.tee 4
        {value} i64.const 65535 i64.le_u local.tee 16 select
        local.tee 5 i64.store offset=80 align=1"""
    delta = "local.get 5 local.get 4 i64.sub"
    if name in ("Sink","Delta"):
        # The task reserves bytes 0..79 outside its arrays in private memory.
        update = f"""
        {cell} i64.load offset=80 align=1 local.set 4
        {cell} i32.const 80 i32.add i32.const 0
        {load} i64.const 65535 i64.le_u local.tee 16 select
        {value} i64.store align=1"""
        delta = f"{value} local.get 4 local.get 16 select local.get 4 i64.sub"
        if name=="Delta":
            delta = f"{value} local.get 4 i64.sub i64.const 0 local.get 16 select"
    result = f"{word}.const -1 local.get 16 select"
    if name=="Result":
        result = "local.get 16 i32.const 1 i32.sub "+("i64.extend_i32_s " if word=="i64" else "")+word+".or"
    return f"""
        {update}
        local.get 1 local.get 9 {delta} i64.add local.tee 9 {wrap}
        {result} {word}.store 1 offset={width*lane}
        {step} local.set 17
    """


def rewrite(text,word,name):
    loop = text.index("            loop  ;; label = @5\n",text.index("  (func (;6;)"))
    start = text.index("\n",loop)+1
    end = text.index("              local.tee 1\n              local.get 12\n",start)
    if text[start:end].count("i64.load offset=80")!=4:
        raise ValueError("Expected four private loads")
    body = "".join(row(word,name,j) for j in range(4))
    return text[:start]+body+f"local.get 1 i32.const {4*old.WIDTHS[word]} i32.add\n"+text[end:]


def build(word):
    prev.p.emit(HERE/word,word,VARIANTS,rewrite)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            p.study(word,args.cpu,"variants",NAMES,KEYS,ENGINES,sources())
