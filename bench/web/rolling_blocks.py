"""Test how long to retain individual checks after the first failed group."""
import argparse

from build import run,SRC
from counter_memory import identity
import rolling_runs as b
import pair_runs as r

VARIANTS = ("Scalar16","Scalar32","Group16","Group32")
NAMES = ("Prior",*VARIANTS,"Prior B")


def sources():
    file = SRC/"rolling_blocks.py"
    return {**b.sources(),str(file):identity(file.read_bytes())}


def build(word):
    folder = b.HERE/word
    width = b.WIDTHS[word]
    wat = run("wasm2wat",folder/"Prior.wasm")
    fn = wat[wat.index("  (func (;6;)"):]
    original = fn.split("      loop  ;; label = @2\n",1)[1].split("        local.get 1\n        local.get 2\n",1)[0]
    if original.count("local.set 1\n")!=4:
        raise ValueError("Expected four separate steps")
    single = original[:len(original)//4]
    guard = b.probes.probe(wat,width,"Guard")
    first = " i64.gt_u if\n"
    before,rest = guard.split(first)
    _,after = rest.split("else\n",1)
    for name in VARIANTS:
        rows = single if name.startswith("Scalar") else original
        limit = int(name[-2:])*width-1
        cold = ("loop\n"+rows+"local.get 1 local.get 2 i32.ge_u br_if 1\n"
                f"local.get 1 i32.const {limit} i32.and br_if 0 end\n")
        path = folder/(name+".source.wat")
        path.write_text(before+first+cold+"else\n"+after)
        run("wat2wasm",path,"-o",folder/(name+".wasm"))


def study(word,cpu):
    files = {}
    for name in NAMES:
        path = b.HERE/word/(name.removesuffix(" B")+".wasm")
        files[name] = dict(wasm=path.read_bytes(),base=0,exports=b.symbols(name,{}))
    dest = b.HERE/word/"blocks"
    dest.mkdir()
    r.harness = lambda:(SRC/"rolling.js").read_text()
    r.ROWS,r.PASSES = b.ROWS,1
    r.study(dest,cpu,dict.fromkeys(b.KEYS,b.WIDTHS[word]),files,sources())


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in b.WIDTHS:
        build(word)
        if args.cpu is not None:
            study(word,args.cpu)
