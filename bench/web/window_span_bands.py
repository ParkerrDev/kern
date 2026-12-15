"""Try shorter bounded spans with a lower threshold after a repeated miss."""
import argparse
from build import SRC
from counter_memory import identity
import window_span_packed as packed
from window_span_packed import retry,p,old,HERE,prev

PLANS = {"Quick":(128,1024,1024),"Return":(256,1024,2048),
         "Repeat":(256,2048,2048),"Extend":(256,4096,2048)}
NAMES = ("Prior","Bridge",*PLANS,"Zig","Prior B")
KEYS = (*packed.KEYS,"bands")
ENGINES = packed.ENGINES


def driver():
    return p.replace(retry.driver(),"const x = island ||",
                     "const x = (key==='bands' && phase<1536 && (seed>>>30)===0) || island ||")


def sources():
    file = SRC/"window_span_bands.py"
    return {**packed.sources(),str(file):identity(file.read_bytes()),"bands.js":identity(driver().encode())}


def rewrite(text,word,name):
    short,long,age = PLANS[name]
    width = old.WIDTHS[word]
    text = packed.rewrite(text,word,"Bridge")
    text = p.replace(text,f"i32.const {width*8192-1} i32.const {width*256-1}",
                     f"i32.const {width*long-1} i32.const {width*short-1}")
    text = p.replace(text,f"i32.const {width*2048} i32.add",f"i32.const {width*age} i32.add")
    # Two consecutive inconclusive groups suffice if the previous span
    # ended recently. The comparison uses the current byte position.
    return p.replace(text,"local.tee 12 i32.const 1 i32.add i64.extend_i32_u",
                     """local.tee 12 i32.const 1 i32.add
          local.get 1 local.get 8 i64.const 32 i64.shr_u i32.wrap_i64 i32.lt_u
          i32.add i64.extend_i32_u""")


def build(word):
    prev.p.emit(HERE/word,word,PLANS,rewrite)


def study(word,cpu):
    files = {}
    for name in NAMES:
        key = name.removesuffix(" B")
        path = HERE/word/(key+".wasm")
        files[name] = dict(wasm=path.read_bytes(),base=131072 if key in prev.PEERS else 0,
                           exports=p.w.symbols(key,{}))
    dest = HERE/word/"bands"
    dest.mkdir()
    p.r.harness = driver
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
