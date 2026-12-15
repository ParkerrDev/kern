"""Vary the rounding point, last load and final narrowing for the RGB map."""
import argparse

from build import SRC
from counter_memory import identity
import weight_probes as p

HERE,KEYS,COPIES = p.HERE,p.KEYS,p.COPIES
COMPILED = HERE/"bias"
TYPES = ("Overlap","Late","Shift","Shift late","Packed","Pack late","Align late")
NAMES = ("Slop",*TYPES,"C SIMD",*COPIES,"Reset")
PASSES = 256
original_sources,original_dots,original_rewrite = p.sources,p.dots,p.rewrite


def sources():
    return {**original_sources(),"weight_bias.py":identity((SRC/"weight_bias.py").read_bytes())}


def kernel(name):
    init,body,lanes = original_dots("Align" if name.startswith("Align") else "Overlap")
    if name.startswith("Shift"):
        init += [p.mask([j for i in range(4,16,3) for j in (i,128,i+1,128)]),"local.set 12",
                 p.mask([j for i in range(6,16,3) for j in (i,128,128,128)]),"local.set 13"]
        # Read the last twelve bytes directly at indices 4..15.
        n = body.index(p.order(range(4,20)))
        del body[n-2:n+1]
        for idx in range(n-2,len(body)):
            body[idx] = {"local.get 7":"local.get 12","local.get 8":"local.get 13"}.get(body[idx],body[idx])
    if name.lower().endswith("late"):
        init[init.index("local.set 9")-1] = "i16x8.splat"
        for _ in range(4):
            n = body.index("local.get 9")
            del body[n:n+2]
        body = [v for op in body for v in ([op,"local.get 9","i16x8.add"]
                                            if op=="i16x8.narrow_i32x4_u" else [op])]
    if name.startswith("Pack"):
        body = [op for op in body if op not in ("i32.const 8","i16x8.shr_u")]
        body[body.index("i8x16.narrow_i16x8_u")] = p.order(range(1,32,2))
    return init,body,lanes


def rewrite(wat,name):
    p.dots = lambda _: kernel(name)
    try:
        return original_rewrite(wat,"Overlap")
    finally:
        p.dots = original_dots


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trial",help="new session below build/web-bench/byte-weights")
    parser.add_argument("--cpu",type=int,default=0)
    args = parser.parse_args()
    if args.trial and not args.trial.isidentifier():
        parser.error("use a new session name without path components")
    p.COMPILED,p.TYPES,p.NAMES,p.sources,p.rewrite = COMPILED,TYPES,NAMES,sources,rewrite
    files = p.build()
    if args.trial:
        p.launch(HERE/args.trial,args.cpu,files,PASSES,sources())
