"""Compare literal fills, wider mask extraction and uniform comparisons."""
import argparse

from build import SRC
from counter_memory import identity
import window_consecutive as run
import window_shifted as shifted
import window_triple as probe
from window_triple import old,base,hit,gate,replace,study,ENGINES,KEYS

NAMES = ("Prior","Flat","Dwords","Same")


def sources():
    path = SRC/"window_uniform.py"
    return {**shifted.sources(),str(path):identity(path.read_bytes())}


def flat(code,word):
    lanes = 16//old.WIDTHS[word]
    return code.replace(f"{word}.const -1 {word}x{lanes}.splat","v128.const i64x2 -1 -1")


def dwords(word):
    # Select the low half of each i64 result. Pair the i32 masks
    # into a byte with a signed narrowing in the other profile.
    if word=="i32":
        return probe.packed(word)
    masks = ""
    for i in (0,32):
        masks += base.fold.combined(word,16,i)
        masks += base.fold.combined(word,16,i+16)
        masks += "i8x16.shuffle 0 1 2 3 8 9 10 11 16 17 18 19 24 25 26 27\ni32x4.bitmask\n"
    return masks+"i32.const 4 i32.shl i32.or\n"


def scan(word,name):
    code = run.scan(word,"Run")
    if name=="Dwords":
        code = replace(code,hit.bits(word,8*old.WIDTHS[word]),dwords(word))
    code = shifted.shift(code,word)
    if name=="Same":
        width = old.WIDTHS[word]
        return code.replace(f"{word}.const -1 {word}x{16//width}.splat","i32.const -1 i8x16.splat")
    return flat(code,word)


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
            study(word,args.cpu,"uniform",NAMES,KEYS,sources())
