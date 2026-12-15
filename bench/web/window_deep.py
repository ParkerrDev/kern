"""Try SIMD only after the shorter checks have already missed."""
import argparse
from build import SRC,run
from counter_memory import identity
import window_prefix as prefix
from window_prefix import old,w,HERE,lanes

NAMES = ("Slop","Deep","More","Both")
KEYS = prefix.KEYS
ENGINES = prefix.ENGINES


def sources():
    path = SRC/"window_deep.py"
    return {**prefix.sources(),str(path):identity(path.read_bytes())}


def change(text,word,name):
    if name=="Both":
        text = lanes.v.change(text,word,"Stores")
    marker = "                local.get 12\n              end\n            end\n            local.tee 12"
    # The nested result blocks require a deeper exit on an exact end.
    step = prefix.prefix(word,32 if name=="Deep" else 64).replace("br 2 end end","br 4 end end")
    limit = "local.get 12 local.get 2 local.get 12 local.get 2 i32.lt_u select local.set 12\n"
    return lanes.span.p.replace(text,marker,limit+step+marker)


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
            lanes.study(word,args.cpu,"deep",files,KEYS,ENGINES,sources())
