"""Test evidence of a rejected stretch before and after a mixed block."""
import argparse

from build import SRC
from counter_memory import identity
import window_follow as follow
from window_follow import base,fold,old,study,ENGINES,KEYS
from window_resume import replace

NAMES = ("Prior","Ahead","Moved","Through")


def sources():
    path = SRC/"window_stride.py"
    return {**follow.sources(),str(path):identity(path.read_bytes())}


def change(text,word,name):
    if name=="Ahead":
        text = follow.change(text,word)
        text = replace(text,"i32.const 80 i32.add local.get 12","i32.const 144 i32.add local.get 12")
        return replace(text,"v128.load 1 offset=64","v128.load 1 offset=128")
    text = fold.change(text,word,"Joined")
    start = text.index("                block  ;; label = @7")
    end = text.index("                local.get 12\n              end\n            end\n            local.tee 12",start)
    scan = text[start:end]
    if name=="Through":
        scan = scan.replace("local.get 12","local.get 2")
    scan = replace(scan,"v128.any_true if\nlocal.get 1 i32.const 64 i32.add local.set 12 br 2 end","v128.any_true br_if 1")
    # The validity flag is free until the first individual replacement.
    stop = "local.get 1 i32.const 64 i32.add local.get 12 local.get 1 local.get 16 i32.ne select local.set 12\n"
    return text[:start]+"local.get 1 local.set 16\n"+scan+stop+text[end:]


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
            study(word,args.cpu,"stride",NAMES,KEYS,sources())
