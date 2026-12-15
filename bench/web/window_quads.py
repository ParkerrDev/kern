"""Check the first four rows before issuing the other loads."""
import argparse

from build import SRC
from counter_memory import identity
import window_consecutive as run
import window_shifted as shifted
import window_triple as probe
from window_triple import old,base,hit,gate,replace,study,ENGINES,KEYS

NAMES = ("Prior","Small","Edge","Phase")


def sources():
    path = SRC/"window_quads.py"
    return {**shifted.sources(),str(path):identity(path.read_bytes())}


def scan(word,name):
    half = old.WIDTHS[word]*4
    size = half if name=="Small" else 2*half
    # The four-row inner loop only starts when the entire update block fits.
    test = hit.bits(word,half)+"local.tee 11"
    mask = ""
    if name=="Phase":
        test = base.fold.combined(word,half)+"v128.any_true"
        mask = hit.bits(word,size)+"local.set 11"
    elif size>half:
        mask = "local.get 11\n"+hit.bits(word,size).removeprefix(hit.bits(word,half))+"local.set 11"
    action = gate.masked.masked(word,size)
    code = f"""block loop block loop
local.get 1 i32.const {size} i32.add local.get 2 i32.gt_u br_if 3
{test} local.get 1 local.get 16 i32.lt_u i32.or br_if 1
{hit.fill(word,half)}
local.get 1 i32.const {half} i32.add local.tee 1 local.get 2 i32.lt_u br_if 0 br 6
end end
{mask}
{action}local.get 12 i32.const 1 i32.sub local.set 16
local.get 1 i32.const {size} i32.add local.tee 1 local.get 2 i32.lt_u br_if 0 br 4
end end
local.get 1 i32.const {size} i32.add
"""
    code = run.consecutive(code,word)
    if size==half:
        code = replace(code,hit.fill(word,2*half),hit.fill(word,half))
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
            study(word,args.cpu,"quads",NAMES,KEYS,sources())
