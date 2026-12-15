"""Share the first update and check two, four or six vectors at once."""
import argparse

from build import SRC
from counter_memory import identity
import window_dual as base
from window_dual import old,hit,study,ENGINES,KEYS

NAMES = ("Prior","Shared","Four","Six")


def sources():
    path = SRC/"window_widths.py"
    return {**base.sources(),str(path):identity(path.read_bytes())}


def shared(word,size):
    first = base.read_at(word,"local.get 11 i32.ctz")
    last = base.read_at(word,"i32.const 31 local.get 11 i32.clz i32.sub")
    fill = hit.fill(word,size)
    return f"""local.get 11 i32.popcnt i32.const 2 i32.gt_u br_if 1
{first}{base.update(word,False)}
local.get 11 i32.popcnt i32.const 2 i32.eq if
{last}{fill}{base.update(word,True)}
else
{fill}
end
{word}.store 1
"""


def change(text,word,name):
    size = {"Shared":32,"Four":64,"Six":96}[name]
    code = base.scan(word,shared(word,size),True,size)
    return base.replace_scan(text,code)


def build(word):
    text = base.original(word)
    for name in NAMES[1:]:
        base.emit(word,name,change(text,word,name))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            study(word,args.cpu,"widths",NAMES,KEYS,sources())
