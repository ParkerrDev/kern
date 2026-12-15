"""Probe reset placement, pairwise reductions and a direct branch after a run."""
import argparse
from build import SRC
from counter_memory import identity
import transition_probes as p
from transition_probes import HERE,old

VARIANTS = ("After","Long","Pairs","Direct")
NAMES = ("Prior","Reset",*VARIANTS,"C groups","Prior B")
KEYS = ("valid","intervals","edges","pulse","scattered")
ENGINES = ("node","webkit")


def sources():
    path = SRC/"transition_variants.py"
    return {**p.sources(),str(path):identity(path.read_bytes())}


def rewrite(text,word,name):
    end = text.index("          else\n            local.get 11\n",text.index("  (func (;6;)"))
    if name=="Pairs":
        text = p.reset(text)
        start = text.index("      loop  ;; label = @2\n",text.index("  (func (;6;)"))
        for op in ("or","and"):
            inst = f"{word}.{op}\n"
            first = text.index(inst,start)
            second = text.index(inst,first+len(inst))
            third = text.index(inst,second+len(inst))
            text = text[:second]+text[second+len(inst):third]+inst+text[third:]
        return text
    if name=="Long":
        end = text.rindex("                br 0",0,end)
    branch = "local.get 1 local.get 2 i32.lt_u br_if 2" if name=="Direct" else ""
    return text[:end]+f"            i32.const 0 local.set 11 {branch}\n"+text[end:]


def build(word):
    p.emit(HERE/word,word,VARIANTS,rewrite)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            p.study(word,args.cpu,"variants",NAMES,KEYS,ENGINES,sources())
