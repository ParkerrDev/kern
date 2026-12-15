"""Repeat the same ordered records at every starting position in a 64-byte line."""
import argparse
import json
from pathlib import Path
import random

from . import argument_windows, digest, images, single_search
from .generate import vector
from ..contract import require

SEEDS = (24536243,84073109)
WIDTH = 557
STRIDE = 640
ROWS = 1632


def records():
    # Use a complete multiple of 24 lanes and two signs. No relation
    # between the offset within the cache line and the first difference.
    rng = random.Random(53281973)
    left = bytearray(rng.randbytes(ROWS*STRIDE))
    right = left.copy()
    choices = [(lane,greater) for lane in range(24) for greater in (False,True)]
    plan = choices*(ROWS//len(choices))
    rng.shuffle(plan)
    reply = bytearray([0])
    for row,(lane,greater) in enumerate(plan):
        i = row*STRIDE+lane
        # A later difference favors the other operand, even at lane 23.
        left[i:i+2] = b"\x80\x00" if greater else b"\x7f\xff"
        right[i:i+2] = b"\x7f\xff" if greater else b"\x80\x00"
        reply.append(2 if greater else 0)
    return bytes(left),bytes(right),bytes(reply)


def programs():
    left,right,reply = records()
    cases = {}
    for start in range(64):
        # Transfer the same number of bytes and compare the same
        # records. All final padding fits inside the last stride.
        before,after = bytes(start),bytes(63-start)
        key = f"{WIDTH}-sweep-{start}"
        item = vector(key,"byte_compare",before+left+after,before+right+after,
                      offset=start,n=WIDTH,needle=STRIDE//16-1)
        cases["prepared",key] = item,reply
    return cases


def run(folder,cpu):
    windows = folder/"windows-run"
    root = folder/"sweep"
    meta = json.loads((windows/"results.json").read_bytes())["inputs"]
    require(meta["study"]==digest(Path(argument_windows.__file__).read_bytes()),"changed window study")
    require(meta["tools"]==images.tool_info() and meta["libc"]==digest(Path("/usr/lib/libc.so.6").read_bytes()),
            "different toolchain or libc")
    if cpu is not None:
        root.mkdir()
        (root/"prepared").symlink_to(windows/"prepared",target_is_directory=True)
    for key,row in meta["programs"].items():
        require(digest((root/key/"program").read_bytes())==row["image"],"changed program")
    inputs = programs()
    meta["modules"][argument_windows.__name__] = meta["study"]
    meta["study"] = digest(Path(__file__).read_bytes())
    meta["cases"] = {k:[digest(v.packet),digest(reply)] for (_,k),(v,reply) in inputs.items()}
    single_search.run(root,inputs,SEEDS,meta,cpu)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    cli.add_argument("--collect",type=int,metavar="CPU")
    args = cli.parse_args()
    run(args.folder.resolve(),args.collect)
