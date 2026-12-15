"""Skip the empty test inside an active span and check longer blocks elsewhere."""
import argparse

from build import SRC
from counter_memory import identity
import window_consecutive as run
import window_shifted as shifted
import window_triple as probe
from window_triple import old,base,hit,gate,replace,study,ENGINES,KEYS

NAMES = ("Prior","Ahead","Fewer","Pairwise")


def sources():
    path = SRC/"window_ahead.py"
    return {**shifted.sources(),str(path):identity(path.read_bytes())}


def scan(word,name):
    size = 8*old.WIDTHS[word]
    step = size//2 if name=="Fewer" else size
    bits = hit.bits(word,size)
    mask = base.fold.combined(word,step)+"v128.any_true"
    if name=="Pairwise":
        # Balance the OR tree at four vectors. Minima can reject
        # the two i32 halves together with one unsigned comparison.
        if word=="i64":
            pair = base.fold.combined
            mask = pair(word,32)+pair(word,32,32)+"v128.or v128.any_true"
        else:
            mask = bits
    action = gate.masked.masked(word,size)
    code = f"""block loop block loop
local.get 1 i32.const {size} i32.add local.get 2 i32.gt_u br_if 3
local.get 1 local.get 16 i32.lt_u br_if 1
{mask} br_if 1
{hit.fill(word,step)}
local.get 1 i32.const {step} i32.add local.tee 1 local.get 2 i32.lt_u br_if 0 br 6
end end
{bits}local.set 11
{action}local.get 12 i32.const 1 i32.sub local.set 16
local.get 1 i32.const {size} i32.add local.tee 1 local.get 2 i32.lt_u br_if 0 br 4
end end
local.get 1 i32.const {size} i32.add
"""
    code = run.consecutive(code,word)
    return shifted.ones(shifted.shift(code,word),word)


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
            study(word,args.cpu,"ahead",NAMES,KEYS,sources())
