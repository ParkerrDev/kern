"""Scan through the end of the complete groups and shorten the fallback only after progress."""
import argparse

from build import SRC
from counter_memory import identity
import window_stride as stride
from window_stride import base,fold,old,study,ENGINES,KEYS
from window_resume import prev

SIZES = {"Half":32,"Line":64,"Double":128}
NAMES = ("Prior",*SIZES)


def sources():
    path = SRC/"window_blocks.py"
    return {**stride.sources(),str(path):identity(path.read_bytes())}


def change(text,word,size):
    # The proposed stop is already in local 12. The existing common
    # clamp still applies to either return value after the scan.
    start = text.index("                local.get 12\n                local.get 2\n                local.get 12")
    end = text.index("              end\n            end\n            local.tee 12",start)
    test = fold.combined(word,size)
    stores = prev.deep.lanes.stores(word,size).rsplit("local.get 1",1)[0]
    code = f"""local.get 1 local.set 16
block loop local.get 1 i32.const {size} i32.add local.get 2 i32.gt_u br_if 1
{test}v128.any_true br_if 1
{stores}local.get 1 i32.const {size} i32.add local.tee 1 local.get 2 i32.lt_u br_if 0 br 4
end end
local.get 1 i32.const {size} i32.add local.get 12 local.get 1 local.get 16 i32.ne select
"""
    return text[:start]+code+text[end:]


def build(word):
    text = base.original(word)
    for name,size in SIZES.items():
        base.emit(word,name,change(text,word,size))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            study(word,args.cpu,"blocks",NAMES,KEYS,sources())
