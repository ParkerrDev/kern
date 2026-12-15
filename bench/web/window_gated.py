"""Keep skipping empty blocks until the first accepted reading in a span."""
import argparse

from build import SRC
from counter_memory import identity
import window_dual as base
import window_masked as masked
from window_dual import old,hit,study,ENGINES,KEYS

NAMES = ("Prior","Gate","Fast","Mark")


def sources():
    path = SRC/"window_gated.py"
    return {**masked.sources(),str(path):identity(path.read_bytes())}


def gated(word,name):
    size = old.WIDTHS[word]*8
    bits = hit.bits(word,size)+"local.tee 11"
    # Before the first update, local 16 equals the aligned scan start.
    # Afterwards it holds the last byte before the proposed stop.
    # That offset cannot equal an aligned cursor on a later fallback.
    test = bits+" local.get 1 local.get 16 i32.lt_u i32.or"
    action = masked.masked(word,size)
    if name=="Fast":
        # The first hit and the second both consume the address on the
        # stack. Keep the mask live only until the last bit is found.
        for which in ("local.get 11 i32.ctz i32.const 7 i32.and",
                      "i32.const 31 local.get 11 i32.clz i32.sub"):
            read = base.read_at(word,which)
            addr = read.split(" local.tee 16")[0]
            action = base.replace(action,read,addr+f" {word}.load 1 local.set 3 "+addr+"\n")
    if name=="Mark":
        # The low bit is clear in the aligned start and set in the sentinel.
        test = bits+" local.get 1 local.get 12 i32.lt_u local.get 16 i32.and i32.or"
        action += "i32.const -1 local.set 16\n"
    else:
        action += "local.get 12 i32.const 1 i32.sub local.set 16\n"
    return base.replace(base.scan(word,action,True,size),bits,test)


def change(text,word,name):
    return base.replace_scan(text,gated(word,name))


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
            study(word,args.cpu,"gated",NAMES,KEYS,sources())
