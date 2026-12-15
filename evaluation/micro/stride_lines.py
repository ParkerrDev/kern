"""Fixed comparison sequences with strides at four residues modulo 64."""
import argparse
import json
from pathlib import Path
import random

from . import argument_windows, digest, images, single_search
from .generate import vector
from ..contract import require

SEEDS = (68051639,24137987)
WIDTHS = (143,246,341,460,599,694,849,981)
RESIDUES = (0,16,32,48)


def records(width,start,spacing):
    # Balance every lane and sign separately in each of four interleaved
    # groups. Even the largest stride leaves room for every last record.
    count = ((1<<20)-start)//(spacing+48)//192*192
    require(count>=384,"insufficient rows for a long comparison")
    rng = random.Random(38571+width)
    lanes = [(i,s) for i in range(24) for s in (0,2)]
    plan = [None]*count
    for group in range(4):
        plan[group::4] = rng.sample(lanes*(count//192),count//4)
    left = bytearray(rng.randbytes(count*width))
    right = left.copy()
    reply = bytearray([0])
    for j,(lane,answer) in enumerate(plan):
        at = j*width+lane
        low,high = b"\x7f\xff",b"\x80\x00"
        left[at:at+2],right[at:at+2] = (low,high) if answer==0 else (high,low)
        reply.append(answer)
    return bytes(left),bytes(right),bytes(reply)


def layout(data,start,width,step):
    packed = bytes(step-width).join(data[j:j+width] for j in range(0,len(data),width))
    return bytes(start)+packed


def programs():
    cases = {}
    for index,width in enumerate(WIDTHS):
        start = (7+13*index)%64
        spacing = (width+63)//64*64
        left,right,reply = records(width,start,spacing)
        for residue in RESIDUES:
            step = spacing+residue
            key = f"{width}-stride-{residue}"
            item = vector(key,"byte_compare",layout(left,start,width,step),layout(right,start,width,step),
                          offset=start,n=width,needle=step//16-1)
            cases["prepared",key] = item,reply
    require(len(cases)==32,"wrong stride suite")
    return cases


def run(folder,cpu):
    windows = folder/"windows-run"
    root = folder/"stride"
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
