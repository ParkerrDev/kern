"""Limit conditional updates to a short distance after a possible match."""
import argparse

from build import SRC
from counter_memory import identity
import window_dual as base
import window_masked as masked
from window_dual import old,hit,study,ENGINES,KEYS

NAMES = ("Prior","Near","Recent","Two")


def sources():
    path = SRC/"window_active.py"
    return {**masked.sources(),str(path):identity(path.read_bytes())}


def active(word,blocks,pairs):
    size = old.WIDTHS[word]*8
    limit = size*blocks
    read = base.read_at(word,"local.get 11 i32.ctz i32.const 7 i32.and")
    addr = read.split(" local.tee 16")[0]
    first = f"{addr} {word}.load 1 local.set 3 {addr}\n"
    if not pairs:
        first += "local.get 1 local.get 16 local.get 11 select local.set 16\n"
    action = base.prev.replace(masked.masked(word,size),read,first)
    # Keep the last position in local 16. It still equals the start
    # exactly when the scan has not consumed a block.
    test = hit.bits(word,size)+f"""local.tee 11
local.get 1 local.get 16 i32.sub i32.const {limit} i32.lt_u i32.or"""
    template = base.scan(word,action,True,size)
    return base.prev.replace(template,hit.bits(word,size)+"local.tee 11",test)


def change(text,word,name):
    distance = {"Near":4,"Recent":12,"Two":32}[name]
    return base.replace_scan(text,active(word,distance,name=="Two"))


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
            study(word,args.cpu,"active",NAMES,KEYS,sources())
