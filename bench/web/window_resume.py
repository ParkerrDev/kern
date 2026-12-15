"""Vary the delay before checking for another fully rejected block."""
import argparse
from functools import partial

from build import SRC,OUT,run
from counter_memory import identity
from pair_report import read
import window_order_runs as prev
from window_order_runs import old,r,w

BASE = "d6efb84a0da98fd3b20dfea3317ae9e1dbfb1617"
HERE = OUT/"window-resume"
HISTORY = SRC/"history/window-order"
DELAYS = {"One":64,"Two":128,"Four":256}
NAMES = ("Prior",*DELAYS)
ENGINES = ("node","webkit")
KEYS = ("gaps","rotate","scattered","valid","intervals","irregular","drift","short")
replace = prev.span.p.replace


def sources():
    f = SRC/"window_resume.py"
    return {**prev.sources(0),str(f):identity(f.read_bytes())}


def original(word):
    folder = HERE/word
    folder.mkdir(parents=True,exist_ok=True)
    data = (prev.HERE/word/"Vector.wasm").read_bytes()
    if identity(data)["sha256"]!=read(HISTORY/"builds.json")[word]["modules"]["Vector"]["sha256"]:
        raise ValueError("Expected the original SIMD build")
    path = folder/"Prior.wasm"
    path.write_bytes(data)
    return run("wasm2wat",path)


def retry(text,size):
    # The existing clamp still limits the individual loop to whole groups.
    marker = "                    i32.eqz\n                    br_if 1 (;@7;)\n"
    return replace(text,marker,f"i32.eqz if local.get 1 i32.const {size} i32.add local.set 12 br 2 end\n")


def emit(word,name,text):
    path = HERE/word/(name+".source.wat")
    dest = HERE/word/(name+".wasm")
    path.write_text(text)
    run("wat2wasm",path,"-o",dest)
    run("wasm-validate",dest)


def build(word):
    text = original(word)
    for name,size in DELAYS.items():
        emit(word,name,retry(text,size))


def study(word,cpu,tag,names,keys,fingerprint,engines=ENGINES):
    dest = HERE/word/tag
    dest.mkdir()
    files = {name:dict(wasm=(HERE/word/(name+".wasm")).read_bytes(),base=0,exports=w.symbols(name,{}))
             for name in names}
    r.harness = partial(prev.driver,0)
    r.ROWS,r.PASSES,r.ENGINES = old.ROWS,1,engines
    r.study(dest,cpu,dict.fromkeys(keys,old.WIDTHS[word]),files,fingerprint)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            study(word,args.cpu,"retry",NAMES,KEYS,sources())
