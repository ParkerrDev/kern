"""Find a single possible update within a 32-byte block."""
import argparse

from build import SRC
from counter_memory import identity
import window_retry as base
from window_retry import old,prev,study,ENGINES,KEYS

NAMES = ("Prior","Direct","Later","Brief")


def sources():
    path = SRC/"window_hit.py"
    return {**base.sources(),str(path):identity(path.read_bytes())}


def bits(word,size):
    lanes = 16//old.WIDTHS[word]
    result = ""
    for i in range(size//16):
        result += prev.blocks.fold.combined(word,16,i*16)+f"{word}x{lanes}.bitmask\n"
        if i:
            result += f"i32.const {lanes*i} i32.shl i32.or\n"
    return result


def fill(word,size):
    return prev.blocks.prev.deep.lanes.stores(word,size).rsplit("local.get 1",1)[0]


def hit(word,size):
    extend,wrap,shift = ("i64.extend_i32_s","i32.wrap_i64",2) if word=="i32" else ("","",3)
    return f"""local.get 1 local.get 11 i32.ctz i32.const {shift} i32.shl i32.add
local.tee 11 {word}.load 1 local.set 3
{fill(word,size)}
local.get 17 i64.load offset=80 align=1 local.set 4
local.get 17 local.get 3 {extend} local.tee 5 i64.store offset=80 align=1
local.get 11 local.get 9 local.get 5 local.get 4 i64.sub i64.add local.tee 9
{wrap} {word}.store 1
local.get 17 i32.const 8 i32.add i32.const 504 i32.and local.set 17
"""


def change(text,word,name):
    start = text.index("                    local.get 1\n                    v128.load 1")
    end = text.index("                    local.get 1\n                    i32.const 32\n",start)
    test = bits(word,32)
    if name=="Later":
        test = prev.blocks.fold.combined(word,32)+"v128.any_true if (result i32)\n"+test+"else i32.const 0 end\n"
    count = "local.tee 11 i32.popcnt i32.const 1 i32.gt_u if\n"
    # Keep the scan start for the fallback when the whole block looks valid.
    count += "local.get 11 i32.popcnt i32.const 2 i32.eq if i32.const -1 local.set 16 end br 2 end\n"
    if name=="Brief":
        code = test+"local.tee 11 if local.get 11 i32.popcnt i32.const 2 i32.le_u if i32.const -1 local.set 16 end br 2 end\n"+fill(word,32)
    else:
        code = test+count+"local.get 11 if\n"+hit(word,32)+"else\n"+fill(word,32)+"end\n"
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
            study(word,args.cpu,"hit",NAMES,KEYS,sources())
