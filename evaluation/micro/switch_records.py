"""Exercise repeated changes in the first unequal byte of each record."""
import argparse
import json
from pathlib import Path
import random

from . import argument_windows, digest, images, single_search
from .generate import vector
from ..contract import require

SEEDS = (23550713, 68114939)
WIDTHS = (129,235,350,407,552,663,768,769)
KINDS = ("runs","equal","outlier","alternating","leading","uniform","boundary","pair")


def position(kind,i,width,head,near,late,anywhere):
    if kind=="runs":
        return head if (i//57)%2==0 else width-64+head
    if kind=="equal":
        return None if i%23==22 else head
    if kind=="outlier":
        return late if i%33==32 else head
    if kind=="alternating":
        return near if (i//16)%2==0 else late
    if kind=="leading":
        return anywhere if i%4==0 else 0
    if kind=="boundary":
        return 63+i%2
    if kind=="pair":
        return 16*(i%2)
    return anywhere


def packet(width,kind):
    require(width in WIDTHS and kind in KINDS,"unknown switch study case")
    rng = random.Random(19405857+width)
    stride = 16*((width+15)//16+rng.randrange(1,5))
    start = rng.randrange(1,128)
    count = (1048576-start)//stride
    left = rng.randbytes(start+count*stride)
    right = bytearray(left)
    reply = bytearray([0])
    for i in range(count):
        pos = start+i*stride
        # All eight patterns start with the same bytes and candidate positions.
        lane = position(kind,i,width,rng.randrange(64),rng.randrange(128),
                        width-128+rng.randrange(128),rng.randrange(width))
        if lane is not None:
            first = pos+lane
            right[first] ^= 255
            if lane+1<width:
                right[first+1] = 255 if left[first]>right[first] else 0
        a,b = left[pos:pos+width],right[pos:pos+width]
        reply.append(1+(a>b)-(a<b))
    item = vector(f"{width}-{kind}","byte_compare",left,bytes(right),
                  offset=start,n=width,needle=stride//16-1)
    return item,bytes(reply)


def programs():
    inputs = (packet(w,k) for w in WIDTHS for k in KINDS)
    return {("prepared",v.label):(v,reply) for v,reply in inputs}


def run(folder,cpu):
    windows = folder/"windows-run"
    root = folder/"switches"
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
