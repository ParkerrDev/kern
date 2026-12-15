"""Compare three retry rules when a vector scan makes no progress."""
import argparse
from functools import partial

from build import SRC,OUT,run
from counter_memory import identity
from pair_report import read
import window_resume_runs as prev
from window_resume_runs import old,r,w,replace

BASE = "4cceb52b966c9c0e7d43db27cd9ef6dc4596e088"
HERE = OUT/"window-sparse"
HISTORY = SRC/"history/window-resume"
NAMES = ("Prior","Always","Single","Next")
ENGINES = ("node","webkit")
KEYS = ("salt","gaps","dense","steps","scattered","short","switch","valid","irregular","rotate")


def sources():
    f = SRC/"window_retry.py"
    return {**prev.sources(0),str(f):identity(f.read_bytes())}


def original(word):
    folder = HERE/word
    folder.mkdir(parents=True,exist_ok=True)
    data = (prev.HERE/word/"Slop.wasm").read_bytes()
    if identity(data)["sha256"]!=read(HISTORY/"builds.json")[word]["modules"]["Slop"]["sha256"]:
        raise ValueError("Changed SIMD control")
    path = folder/"Prior.wasm"
    path.write_bytes(data)
    return run("wasm2wat",path)


def change(text,word,name):
    start = text.index("                    v128.any_true\n")
    end = text.index("                    local.get 1\n",start)
    if name=="Always":
        return replace(text,"                local.get 1\n                local.set 16\n                block",
                       "                i32.const -1 local.set 16\n                block")
    if name=="Single":
        kind = "i32x4" if word=="i32" else "i64x2"
        # After a hit the original block is processed in full. The mask
        # chooses the retry distance only, so paired lanes may alias.
        code = f"""{kind}.bitmask i32.popcnt local.tee 11 if
local.get 11 i32.const 1 i32.eq if i32.const -1 local.set 16 end br 2 end
"""
    else:
        test = prev.blocks.fold.combined(word,32,32)
        code = f"""v128.any_true if
local.get 1 i32.const 64 i32.add local.get 2 i32.gt_u br_if 2
{test}v128.any_true br_if 2
i32.const -1 local.set 16 br 2 end
"""
    return text[:start]+code+text[end:]


def emit(word,name,text):
    path = HERE/word/(name+".source.wat")
    dest = path.with_name(name+".wasm")
    path.write_text(text)
    run("wat2wasm",path,"-o",dest)
    run("wasm-validate",dest)


def build(word):
    text = original(word)
    for name in NAMES[1:]:
        emit(word,name,change(text,word,name))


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
