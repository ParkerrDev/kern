"""Move dot constants outside the loop and compare the same algorithms in C."""
import argparse
import re

from build import SRC, run
from counter_memory import identity
from records import body
import channel_probes as p

TRIALS = ("weights","more")
CANDIDATES = ("Preload","PreloadConst","PreloadAdd")
EXTRA = ("C dot","C add")
NAMES = ("Original","Hoist","Dot",*CANDIDATES,*EXTRA,"Copy","Reset")


def sources():
    return {**p.sources(),**{k:identity((SRC/k).read_bytes()) for k in ("channel_weights.py","channel_dots.c")}}


def build_c(folder,name):
    flags = ["clang","--target=wasm32","-ffreestanding","-msimd128","-O3"]
    if name=="C add":
        flags.append("-DSEPARATE")
    for mode,ext in (("-S",".s"),("-c",".o")):
        run(*flags,mode,SRC/"channel_dots.c","-o",folder/(name+ext))
    run("wasm-ld","--no-entry","--strip-all","--export=dot_channels",
        folder/(name+".o"),"-o",folder/(name+".wasm"))
    return {p.KEY:"dot_channels"}


def rewrite(wat,name):
    key = "Dot"+name.removeprefix("Preload")
    wat = p.rewrite(wat,key)
    idx = int(re.search(r'\(export "map[.]intensity" \(func (\d+)\)\)',wat)[1])
    old = body(wat,idx)[5:]
    moves = []
    def preload(match):
        slot = str(4+len(moves))
        moves.append(match[0]+" local.set "+slot+"\n")
        return "local.get "+slot
    new = re.sub(r"(?:i\d+.const \d+ i\d+x\d+.splat|v128.const i32x4(?: \d+){4})",preload,old)
    if len(moves)!=(4 if name=="PreloadAdd" else 3) or wat.count(old)!=1:
        raise ValueError("Expected dot weights")
    return wat.replace(old,new.replace("block ","".join(moves)+"block ",1))


def variants():
    inputs = p.variants()
    folder = p.HERE/"variants"
    wat = run("wasm2wat",folder/"Original.wasm")
    for name in CANDIDATES:
        raw = p.reassemble(folder/(name+".wasm"),rewrite(wat,name))
        inputs[name] = dict(wasm=raw,base=0,exports=inputs["Original"]["exports"])
    for name in EXTRA:
        exports = build_c(folder,name)
        raw = (folder/(name+".wasm")).read_bytes()
        inputs[name] = dict(wasm=raw,base=131072,exports=exports)
    return inputs


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    files = variants()
    if args.cpu is not None:
        for tag in TRIALS:
            folder = p.HERE/tag
            folder.mkdir(exist_ok=True)
            p.r.study(folder,args.cpu,{p.KEY:3},{n:files[n] for n in NAMES},sources())
