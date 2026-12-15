"""Switch back to empty-block scans at a planned span boundary."""
import argparse

from build import SRC
from counter_memory import identity
import window_dual as base
import window_masked as masked
from window_dual import old,hit,study,ENGINES,KEYS

NAMES = ("Prior","Plan","Cap","Half")


def sources():
    path = SRC/"window_planned.py"
    return {**masked.sources(),str(path):identity(path.read_bytes())}


def planned(word,name):
    size = old.WIDTHS[word]*8
    if name=="Half":
        size = 32
    lanes = size//old.WIDTHS[word]
    bits = hit.bits(word,size)+"local.tee 11"
    action = masked.masked(word,size)
    test = "local.get 1 local.get 12 i32.lt_u"
    if name=="Cap":
        # Leave local 16 at the start, so the budget is a fixed
        # number of blocks instead of the original individual span.
        for which in ("local.get 11 i32.ctz i32.const 7 i32.and",
                      "i32.const 31 local.get 11 i32.clz i32.sub"):
            read = base.read_at(word,which)
            addr = read.split(" local.tee 16")[0]
            action = base.replace(action,read,addr+f" {word}.load 1 local.set 3 "+addr+"\n")
        test = f"local.get 1 local.get 16 i32.sub i32.const {size*32} i32.lt_u"
    if name=="Half" and lanes==8:
        test = "local.get 1 i32.const 512 i32.add local.get 12 i32.lt_u"
    return base.replace(base.scan(word,action,True,size),bits,bits+" "+test+" i32.or")


def change(text,word,name):
    return base.replace_scan(text,planned(word,name))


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
            study(word,args.cpu,"planned",NAMES,KEYS,sources())
