"""Enter the conditional path after nearby nonempty blocks."""
import argparse

from build import SRC
from counter_memory import identity
import window_dual as base
import window_masked as masked
from window_dual import old,hit,study,ENGINES,KEYS

NAMES = ("Prior","Close","Long","Clump")


def sources():
    path = SRC/"window_close.py"
    return {**masked.sources(),str(path):identity(path.read_bytes())}


def nearby(word,name):
    size = old.WIDTHS[word]*8
    read = base.read_at(word,"local.get 11 i32.ctz i32.const 7 i32.and")
    addr = read.split(" local.tee 16")[0]
    first = f"{addr} {word}.load 1 local.set 3 {addr}\n"
    # A marker one byte past a block start records a nonempty block.
    # A larger lead keeps the conditional update enabled. Empty blocks
    # in that span leave the marker unchanged.
    lead = 16 if name=="Long" else 6
    first += f"""local.get 1 i32.const {size*lead+1} i32.const 1
local.get 1 local.get 16 i32.sub i32.const {size} i32.lt_s
"""
    if name=="Clump":
        first += "local.get 11 i32.popcnt i32.const 2 i32.eq i32.and\n"
    first += "select i32.add local.get 16 local.get 11 select local.set 16\n"
    action = base.replace(masked.masked(word,size),read,first)
    last = base.read_at(word,"i32.const 31 local.get 11 i32.clz i32.sub")
    action = base.replace(action,last,last.replace("tee 16","tee 11").replace("get 16","get 11"))
    bits = hit.bits(word,size)+"local.tee 11"
    test = bits+" local.get 1 local.get 16 i32.lt_u i32.or"
    return base.replace(base.scan(word,action,True,size),bits,test)


def change(text,word,name):
    return base.replace_scan(text,nearby(word,name))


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
            study(word,args.cpu,"close",NAMES,KEYS,sources())
