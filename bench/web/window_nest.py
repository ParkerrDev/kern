"""Keep the all-rejected loop separate from the single valid lane."""
import argparse

from build import SRC
from counter_memory import identity
import window_hit as hit
from window_hit import old,prev,study,ENGINES,KEYS,base

NAMES = ("Prior","Outer","Early","Wide")


def sources():
    path = SRC/"window_nest.py"
    return {**hit.sources(),str(path):identity(path.read_bytes())}


def change(text,word,name):
    start = text.index("                block  ;; label = @7")
    end = text.index("                local.get 12\n                local.get 1\n                local.get 16",start)
    size = 64 if name=="Wide" else 32
    test = prev.blocks.fold.combined(word,size)+"v128.any_true"
    select = hit.bits(word,size)+"local.set 11"
    if name=="Early":
        test,select = hit.bits(word,size)+"local.tee 11",""
    code = f"""block loop block loop
local.get 1 i32.const {size} i32.add local.get 2 i32.gt_u br_if 3
{test} br_if 1
{hit.fill(word,size)}
local.get 1 i32.const {size} i32.add local.tee 1 local.get 2 i32.lt_u br_if 0 br 6
end end
{select}
local.get 11 i32.popcnt i32.const 1 i32.gt_u if
local.get 11 i32.popcnt i32.const 2 i32.eq if i32.const -1 local.set 16 end br 2 end
{hit.hit(word,size)}
local.get 1 i32.const {size} i32.add local.tee 1 local.get 2 i32.lt_u br_if 0 br 4
end end
local.get 1 i32.const {size} i32.add
"""
    return text[:start]+code+text[end:]


def build(word):
    text = base.original(word)
    for name in NAMES[1:]:
        base.emit(word,name,change(text,word,name))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            study(word,args.cpu,"nest",NAMES,KEYS,sources())
