"""Compare a mask with checking a short run just beyond the first mixed block."""
import argparse
from functools import partial

from build import SRC
from counter_memory import identity
import window_fold as fold
from window_fold import base,old,ENGINES
from window_resume import prev,w,r,HERE,replace

NAMES = ("Prior","Mask","Peek","Next")
KEYS = (*base.KEYS,"couple","dense","steps","mixedHigh")


def driver(count):
    return replace(prev.driver(count),"const x = key==='rotate'", """const x = key==='couple' ? (i%509<2 ? seed&65535 : single) :
                key==='dense' ? (i%61 ? single : seed&65535) :
                key==='steps' ? (i%256<8 ? seed&65535 : single) :
                key==='rotate'""")


def sources():
    path = SRC/"window_follow.py"
    return {**fold.sources(),str(path):identity(path.read_bytes()),"follow.js":identity(driver(0).encode())}


def change(text,word):
    # Keep the leading classification. Inspect only the next 16 bytes
    # when deciding whether to continue checking individual rows.
    text = fold.change(text,word,"Peek")
    start = text.index("v128.any_true if local.get 1 i32.const 96")
    end = text.index("local.get 1 i32.const 64 i32.add local.set 12",start)
    probe = "v128.any_true if local.get 1 i32.const 80 i32.add local.get 12 i32.gt_u br_if 2\n"
    probe += "local.get 1 v128.load 1 offset=64 "+prev.deep.lanes.all_high(word)+" i32.eqz br_if 2\n"
    return text[:start]+probe+text[end:]


def build(word):
    text = base.original(word)
    base.emit(word,"Next",change(text,word))


def study(word,cpu,tag,names,keys,fingerprint):
    dest = HERE/word/tag
    dest.mkdir()
    files = {n:dict(wasm=(HERE/word/(n+".wasm")).read_bytes(),base=0,exports=w.symbols(n,{}))
             for n in names}
    r.harness = partial(driver,0)
    r.ROWS,r.PASSES,r.ENGINES = old.ROWS,1,ENGINES
    r.study(dest,cpu,dict.fromkeys(keys,old.WIDTHS[word]),files,fingerprint)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            study(word,args.cpu,"follow",NAMES,KEYS,sources())
