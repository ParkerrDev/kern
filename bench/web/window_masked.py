"""Check a conditional first replacement even when the entire block is invalid."""
import argparse

from build import SRC
from counter_memory import identity
import window_dual as base
from window_dual import old,hit,study,ENGINES,KEYS

NAMES = ("Prior","Masked","Line","Partial")


def sources():
    path = SRC/"window_masked.py"
    return {**base.sources(),str(path):identity(path.read_bytes())}


def masked(word,size):
    # If no bit is set, ctz returns 32. Clamp the index to the block.
    # No match rewrites the same cell and does not advance the cursor.
    lanes = size//old.WIDTHS[word]
    first = base.read_at(word,f"local.get 11 i32.ctz i32.const {lanes-1} i32.and")
    last = base.read_at(word,"i32.const 31 local.get 11 i32.clz i32.sub")
    fill = hit.fill(word,size)
    extend = "i64.extend_i32_s" if word=="i32" else ""
    wrap = "i32.wrap_i64" if word=="i32" else ""
    return f"""local.get 11 i32.popcnt i32.const 2 i32.gt_u br_if 1
{first}
local.get 17 i64.load offset=80 align=1 local.set 4
local.get 17 local.get 3 {extend} local.get 4 local.get 11 select local.tee 5 i64.store offset=80 align=1
local.get 9 local.get 5 local.get 4 i64.sub i64.add local.tee 9 {wrap} {word}.const -1 local.get 11 select
local.get 17 i32.const 8 i32.const 0 local.get 11 select i32.add i32.const 504 i32.and local.set 17
local.get 11 i32.popcnt i32.const 2 i32.eq if
{last}{fill}{base.update(word,True)}
else
{fill}
end
{word}.store 1
"""


def change(text,word,name):
    size = 64 if name=="Line" else 32
    test = hit.bits(word,size)+"local.set 11"
    if name=="Partial":
        # Test a longer i64 block and a shorter i32 block.
        size = 128 if word=="i64" else 16
        test = hit.bits(word,size)+"local.set 11"
    code = f"""block loop
local.get 1 i32.const {size} i32.add local.get 2 i32.gt_u br_if 1
{test}
{masked(word,size)}
local.get 1 i32.const {size} i32.add local.tee 1 local.get 2 i32.lt_u br_if 0 br 4
end end
local.get 1 i32.const {size} i32.add
"""
    return base.replace_scan(text,code)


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
            study(word,args.cpu,"masked",NAMES,KEYS,sources())
