"""Compare short consecutive runs with rearrangements of the empty test."""
import argparse

from build import SRC
from counter_memory import identity
import window_triple as probe
from window_triple import old,base,hit,gate,replace,study,ENGINES,KEYS

NAMES = ("Prior","Run","Flag","Late")


def sources():
    path = SRC/"window_consecutive.py"
    return {**probe.sources(),str(path):identity(path.read_bytes())}


def consecutive(code,word):
    width = old.WIDTHS[word]
    # Leave the pair case alone. For a run of three, load and update
    # the first two valid rows before reading the third and filling.
    first = base.read_at(word,"local.get 11 i32.ctz")
    step = f"""local.get 16 i32.const {width} i32.add local.tee 16
{word}.load 1 local.set 3 local.get 16
"""
    start = "local.get 11 i32.popcnt i32.const 2 i32.gt_u"
    code = replace(code,start+" br_if 1",f"""{start} if
local.get 11 local.get 11 i32.ctz i32.shr_u i32.const 7 i32.ne br_if 2
{first}{base.update(word,False)}{step}{base.update(word,False)}
{step}{hit.fill(word,8*width)}{base.update(word,True)}
{word}.store 1 {word}.store 1
else""")
    marker = "i32.const -1 local.set 16" if "i32.const -1 local.set 16" in code else "local.get 12"
    return replace(code,f"{word}.store 1\n"+marker,f"{word}.store 1\nend\n"+marker)


def scan(word,name):
    size = 8*old.WIDTHS[word]
    code = gate.gated(word,"Mark" if name=="Flag" else "Gate")
    if name=="Late":
        bits = hit.bits(word,size)
        code = replace(code,bits+"local.tee 11",base.fold.combined(word,size)+"v128.any_true")
        code = replace(code,"end end\n\nlocal.get 11","end end\n"+bits+"local.set 11\nlocal.get 11")
    return consecutive(code,word)


def build(word):
    text = probe.original(word)
    for name in NAMES[1:]:
        probe.emit(word,name,base.replace_scan(text,scan(word,name)))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            study(word,args.cpu,"consecutive",NAMES,KEYS,sources())
