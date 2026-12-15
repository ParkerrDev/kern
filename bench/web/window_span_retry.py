"""Measure isolated clusters and recovery after a change of input pattern."""
import argparse
from build import SRC
from counter_memory import identity
import window_span_variants as v
from window_span_variants import p,old,HERE,prev

RETRIES = ("Rearm","Hold","Adaptive","Recent")
NAMES = ("Prior","Stretch",*RETRIES,"Zig","Prior B")
KEYS = ("irregular","scattered","sparse","islands","switch","pulse","valid")
ENGINES = ("node","chromium")


def driver():
    return p.replace(prev.driver(),"const x = high ||", """const phase = i%8192
      const island = key==='islands' && i%4096<48 && i%4===0
      const change = key==='switch' && (phase<192 ? (seed>>>30)===0 : (phase-192)%37<19)
      const x = island || change || high ||""")


def sources():
    file = SRC/"window_span_retry.py"
    return {**v.sources(),str(file):identity(file.read_bytes()),"islands.js":identity(driver().encode())}


def rewrite(text,word,name):
    head,middle,tail = p.limits(text)
    width = old.WIDTHS[word]
    at = middle.index(f"i32.const {1024*width-1}\n")
    end = middle.index("              else\n",at)
    if name in ("Rearm","Hold"):
        # A third miss requests the long span again on any inconclusive
        # group within the first few rows that follow the boundary.
        rows = 64 if name=="Rearm" else 256
        middle = p.replace(middle,"i32.eq\n              if","i32.ge_u\n              if")
        end = middle.index("              else\n",at)
        middle = middle[:end]+f"""
                local.tee 12 i32.const {width*rows+2} i32.add local.set 11 local.get 12
        """+middle[end:]
    else:
        # An additional local holds the expiration point of the last span.
        short,long,age = (128,8192,2048) if name=="Adaptive" else (256,4096,1024)
        start = head.index("  (func (;6;)")
        intro = head.index(")\n    global.get 5",start)
        head = head[:intro]+" i32"+head[intro:]
        middle = middle[:at]+f"""
                i32.const {width*long-1} i32.const {width*short-1}
                local.get 1 local.get 18 i32.lt_u select
                i32.or i32.const 1 i32.add
                local.tee 12 i32.const {width*age} i32.add local.set 18 local.get 12
        """+middle[end:]
    return head+middle+tail


def build(word):
    prev.p.emit(HERE/word,word,RETRIES,rewrite)


def study(word,cpu):
    files = {}
    for name in NAMES:
        key = name.removesuffix(" B")
        path = HERE/word/(key+".wasm")
        files[name] = dict(wasm=path.read_bytes(),base=131072 if key in prev.PEERS else 0,
                           exports=p.w.symbols(key,{}))
    dest = HERE/word/"retry"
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
