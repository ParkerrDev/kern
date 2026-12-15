"""Measure constant shifts, uniform rejection values and pairwise packing."""
import argparse

from build import SRC
from counter_memory import identity
import window_consecutive as run
import window_triple as probe
from window_triple import old,base,hit,gate,replace,study,ENGINES,KEYS

NAMES = ("Prior","Shift","Ones","Join")


def sources():
    path = SRC/"window_shifted.py"
    return {**run.sources(),str(path):identity(path.read_bytes())}


def shift(code,word):
    if word=="i32":
        return code.replace("i32.const 65535 i32x4.splat i32x4.le_u",
                            "i32.const 16 i32x4.shr_u i32.const 0 i32x4.splat i32x4.eq")
    return code.replace("i64.const -65536 i64x2.splat v128.and","i32.const 16 i64x2.shr_u")


def ones(code,word):
    lanes = 16//old.WIDTHS[word]
    return code.replace(f"{word}.const -1 {word}x{lanes}.splat","i32.const 0 i32x4.splat v128.not")


def join(word):
    # Take the low four bytes of each all-ones or all-zero
    # comparison. With i32, use the low two bytes instead.
    width = old.WIDTHS[word]
    size = width//2
    order = " ".join(str(i+j) for i in range(0,32,width) for j in range(size))
    pairs = ""
    for offset in range(0,width*8,16):
        pairs += base.fold.combined(word,16,offset)
        if offset%32:
            pairs += f"i8x16.shuffle {order}\n"
    if word=="i64":
        pairs += "i16x8.narrow_i32x4_s\n"
    return pairs+"i16x8.bitmask\n"


def scan(word,name):
    code = run.scan(word,"Run")
    if name=="Join":
        code = replace(code,hit.bits(word,8*old.WIDTHS[word]),join(word))
    code = shift(code,word)
    return code if name=="Shift" else ones(code,word)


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
            study(word,args.cpu,"shifted",NAMES,KEYS,sources())
