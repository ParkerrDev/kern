"""Keep packed comparisons with shorter rejection constants."""
import argparse

from build import SRC
from counter_memory import identity
import window_consecutive as run
import window_shifted as shifted
import window_uniform as uniform
import window_triple as probe
from window_triple import old,base,hit,gate,replace,study,ENGINES,KEYS

NAMES = ("Prior","Plain","Invert","Octets")


def sources():
    path = SRC/"window_compact.py"
    return {**uniform.sources(),str(path):identity(path.read_bytes())}


def scan(word,name):
    code = run.scan(word,"Run")
    code = replace(code,hit.bits(word,8*old.WIDTHS[word]),uniform.dwords(word))
    code = shifted.shift(code,word)
    if name=="Invert":
        return shifted.ones(code,word)
    if name=="Octets":
        width = old.WIDTHS[word]
        return code.replace(f"{word}.const -1 {word}x{16//width}.splat","i32.const -1 i8x16.splat")
    return code


def build(word):
    text = probe.original(word)
    for name in NAMES[1:]:
        probe.emit(word,name,base.replace_scan(text,scan(word,name)))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            study(word,args.cpu,"compact",NAMES,KEYS,sources())
