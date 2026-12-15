"""Vary the start of the same two sequences of records, keeping the stride fixed."""
import argparse
import json
from pathlib import Path
import random

from . import argument_windows, digest, images, single_search
from .generate import vector
from ..contract import require

SEEDS = (41683907, 73595091)
WIDTHS = (211,723,865,1024)
STARTS = (0,9,29,51)
KINDS = ("packed","near","spaced","quiet")


def packet(width,kind,start):
    require(width in WIDTHS and kind in KINDS and start in STARTS,"unknown record layout")
    # The same padding length per row keeps the start fixed modulo 64.
    # Leave room for the largest start in all four cases.
    stride = 64*((width+63)//64+1)
    count = (1048576-max(STARTS))//stride
    rng = random.Random(29035587+width)
    left = bytes(start)+rng.randbytes(count*stride)
    right = bytearray(left)
    reply = bytearray([0])
    for i in range(count):
        pos = start+i*stride
        # Consume the same random draws in every layout and pattern.
        short,head,tail = rng.randrange(24),rng.randrange(64),rng.randrange(64,width)
        lane = head
        if kind=="packed":
            lane = short
        elif kind=="quiet":
            if i>=96 and i%4:
                lane = None
        elif i>=48:
            gap = 8 if kind=="near" else 9
            k = i-48
            if k%gap==0:
                lane = tail if (k//gap)%2==0 else None
        if lane is not None:
            at = pos+lane
            right[at] ^= 255
            if lane+1<width:
                right[at+1] = 255 if left[at]>right[at] else 0
        a,b = left[pos:pos+width],right[pos:pos+width]
        reply.append(1+(a>b)-(a<b))
    item = vector(f"{width}-{kind}-{start}","byte_compare",left,bytes(right),
                  offset=start,n=width,needle=stride//16-1)
    return item,bytes(reply)


def programs():
    inputs = (packet(w,k,s) for w in WIDTHS for k in KINDS for s in STARTS)
    return {("prepared",v.label):(v,reply) for v,reply in inputs}


def run(folder,cpu):
    windows = folder/"windows-run"
    root = folder/"offsets"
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
