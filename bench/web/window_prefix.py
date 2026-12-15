"""Check for rejected vectors only at the start of an individual span."""
import argparse
from build import SRC,run
from counter_memory import identity
import window_lanes as lanes
from window_lanes import old,w,HERE,all_high,stores

SIZES = {"Prefix":32,"Long":64,"Wide":128}
NAMES = ("Slop",*SIZES)
KEYS = (*lanes.KEYS,"islands")
ENGINES = lanes.ENGINES


def sources():
    path = SRC/"window_prefix.py"
    return {**lanes.sources(),str(path):identity(path.read_bytes())}


def prefix(word,size):
    # Only enter with an entire block before the clamped end. If
    # the last store used the entire span, leave the mixed path.
    code = f"block loop local.get 1 i32.const {size} i32.add local.get 12 i32.gt_u br_if 1\n"
    for i in range(0,size,16):
        code += f"local.get 1 v128.load 1 offset={i} "+all_high(word)
        code += " i32.and\n" if i else "\n"
    code += "i32.eqz br_if 1\n"+stores(word,size).rsplit("local.get 1",1)[0]
    return code+f"local.get 1 i32.const {size} i32.add local.tee 1 local.get 12 i32.lt_u br_if 0 br 2 end end\n"


def change(text,word,name):
    begin = "            loop  ;; label = @5\n"
    return lanes.span.p.replace(text,begin,prefix(word,SIZES[name])+begin)


def build(word):
    folder = HERE/word
    text = run("wasm2wat",folder/"Slop.wasm")
    for name in NAMES[1:]:
        p = folder/(name+".source.wat")
        p.write_text(change(text,word,name))
        run("wat2wasm",p,"-o",folder/(name+".wasm"))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            files = {n:dict(wasm=(HERE/word/(n+".wasm")).read_bytes(),base=0,exports=w.symbols(n,{}))
                     for n in NAMES}
            lanes.study(word,args.cpu,"prefix",files,KEYS,ENGINES,sources())
