"""Reduce high-bit tests before crossing from vector to scalar code."""
import argparse

from build import SRC
from counter_memory import identity
import window_resume as base
from window_resume import old,study,ENGINES,KEYS

NAMES = ("Prior","Joined","Mask","Peek")


def sources():
    path = SRC/"window_fold.py"
    return {**base.sources(),str(path):identity(path.read_bytes())}


def combined(word,size,offset=0):
    # Produce all ones for a lane if any of the vectors has a
    # possibly valid value there. For i32 compare the unsigned minimum.
    code = ""
    for i in range(0,size,16):
        code += f"local.get 1 v128.load 1 offset={offset+i}\n"
        if word=="i64":
            code += "i64.const -65536 i64x2.splat v128.and i64.const 0 i64x2.splat i64x2.eq\n"
        if i:
            code += "v128.or\n" if word=="i64" else "i32x4.min_u\n"
    if word=="i32":
        code += "i32.const 65535 i32x4.splat i32x4.le_u\n"
    return code


def change(text,word,name):
    start = text.index("                    local.get 1\n                    v128.load 1\n")
    end = text.index("                    br_if 1 (;@7;)",start)
    code = combined(word,64)
    if name=="Mask":
        n = 16//old.WIDTHS[word]
        code += f"{word}x{n}.bitmask local.tee 16 if local.get 16 i32.const {2**n-1} i32.eq br_if 2\n"
    elif name=="Peek":
        code += "v128.any_true if local.get 1 i32.const 96 i32.add local.get 12 i32.gt_u br_if 2\n"
        code += combined(word,32,64)+"v128.any_true br_if 2\n"
    else:
        code += "v128.any_true if\n"
    code += "local.get 1 i32.const 64 i32.add local.set 12 br 2 end\n"
    return text[:start]+code+text[text.index("\n",end)+1:]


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
            study(word,args.cpu,"fold",NAMES,KEYS,sources())
