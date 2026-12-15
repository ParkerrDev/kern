"""Check how long a recent run should affect the next stretch of readings."""
import argparse
from build import SRC
from counter_memory import identity
import window_span_retry as retry
from window_span_retry import p,old,HERE,prev

CANDIDATES = ("Grace","Window","Pace","Gap")
NAMES = ("Prior","Recent",*CANDIDATES,"Zig","Prior B")
KEYS,ENGINES = retry.KEYS,retry.ENGINES


def sources():
    path = SRC/"window_span_recovery.py"
    return {**retry.sources(),str(path):identity(path.read_bytes())}


def rewrite(text,word,name):
    width = old.WIDTHS[word]
    if name=="Grace":
        text = retry.rewrite(text,word,"Rearm")
        return p.replace(text,f"i32.const {64*width+2} i32.add",f"i32.const {8*width+2} i32.add")
    if name=="Window":
        text = p.rewrite(text,word,"Nearby")
        text = p.replace(text,f"i32.const {32*width+2} i32.add",f"i32.const {256*width+2} i32.add")
        return p.replace(text,f"i32.const {1024*width-1}\n",f"i32.const {2048*width-1}\n")
    text = retry.rewrite(text,word,"Adaptive")
    short,age = (256,4096) if name=="Pace" else (512,2048)
    text = p.replace(text,f"i32.const {128*width-1}\n",f"i32.const {short*width-1}\n")
    return p.replace(text,f"i32.const {2048*width} i32.add",f"i32.const {age*width} i32.add")


def build(word):
    prev.p.emit(HERE/word,word,CANDIDATES,rewrite)


def study(word,cpu):
    files = {}
    for name in NAMES:
        key = name.removesuffix(" B")
        path = HERE/word/(key+".wasm")
        files[name] = dict(wasm=path.read_bytes(),base=131072 if key in prev.PEERS else 0,
                           exports=p.w.symbols(key,{}))
    dest = HERE/word/"recovery"
    dest.mkdir()
    p.r.harness = retry.driver
    p.r.ROWS,p.r.PASSES,p.r.ENGINES = old.ROWS,1,ENGINES
    p.r.study(dest,cpu,dict.fromkeys(KEYS,old.WIDTHS[word]),files,sources())


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            study(word,args.cpu)
