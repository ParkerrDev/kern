"""Test cyclic orders that separate byte triples into contiguous segments."""
import argparse
import json

from build import SRC, run
from counter_memory import identity
import shuffle_probes as p

TYPES = ("Or pre","Gather pre","Or swizzle","Segments","Segments pre","Segments swizzle","Segments lanes")
NAMES = ("Slop",*TYPES,"C SIMD",*p.COPIES,"Reset")
COPIES,KEYS,HERE = p.COPIES,p.KEYS,p.HERE
COMPILED = HERE/"segments"
PASSES = 128
layout_base, sources_base = p.layout,p.sources


def sources():
    return {**sources_base(),"shuffle_segments.py":identity((SRC/"shuffle_segments.py").read_bytes())}


def layout(name,first):
    if not name.startswith("Segments"):
        return layout_base(name,first)
    order = [3*i%16 for i in range(16)]
    split = [0]*11+[255]*5
    body,init = [],[]

    def get(slot):
        return "local.get "+str(slot)

    def vector(lanes):
        return "v128.const i8x16 "+" ".join(map(str,lanes))

    def shuffle(lanes):
        return "i8x16.shuffle "+" ".join(map(str,lanes))

    def high(low,hi):
        if name=="Segments lanes":
            return [get(low),get(hi),shuffle([i if i<11 else i+16 for i in range(16)])]
        return [get(hi),get(low),get(first) if init else vector(split),"v128.bitselect"]

    if name in ("Segments pre","Segments swizzle"):
        init.extend([vector(split),"local.set "+str(first)])
    if name=="Segments swizzle":
        init.extend([vector(order),"local.set "+str(first+1)])
    for k in (3,4,5):
        body.append(get(k))
        if name=="Segments swizzle":
            body.extend([get(first+1),"i8x16.swizzle"])
        else:
            body.extend([get(k),shuffle(order)])
        body.append("local.set "+str(k))

    # X = a0..5, c0..4, b0..4. Y = b5..10, a6..10, c5..9.
    # Z = c10..15, b11..15, a11..15. Six is a whole-word boundary.
    words = shuffle([i if i<6 else i+16 for i in range(16)])
    body.extend([get(3),get(4),words,"local.set 6"])
    body.extend(high(6,5))
    body.extend([get(3),get(4),get(5),words,shuffle(range(11,27))])
    body.extend(high(3,4))
    body.extend([get(5),shuffle(range(6,22))])
    return init,body,len(init)//2


def build():
    # Run this second matrix in its own process with the first matrix's
    # exact toolchain and validation.
    p.COMPILED,p.TYPES,p.NAMES,p.PASSES = COMPILED,TYPES,NAMES,PASSES
    p.layout,p.sources = layout,sources
    return p.build()


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trial",help="new session directory below build/web-bench/byte-shuffles")
    parser.add_argument("--cpu",type=int,default=0)
    args = parser.parse_args()
    if args.trial and not args.trial.isidentifier():
        parser.error("use a new session name without path components")
    files = build()
    if args.trial:
        p.launch(HERE/args.trial,args.cpu,files)
