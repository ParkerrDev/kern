"""Probe partial windows using the exact prepared comparison executables."""
import argparse
import json
from pathlib import Path
import random

from . import argument_windows, digest, images, single_search
from .generate import vector
from ..contract import require

SEEDS = (73948651,21070369)
WIDTHS = (9,15,17,23,31,33,47,63)
KINDS = ("equal","first","last","mixed")


def packet(width,kind):
    require(width in WIDTHS and kind in KINDS,"unknown window")
    stride = 16*((width+15)//16)
    rng = random.Random(810316+width)
    start = rng.randrange(16)
    count = (1048576-start)//stride
    left = rng.randbytes(start+count*stride)
    right = bytearray(left)
    answer = bytearray([0])
    for pos in range(start,len(left),stride):
        if kind=="mixed":
            if rng.randrange(4):
                # Change one or more distinct bytes, possibly in the overlap.
                for i in rng.sample(range(width),rng.randint(1,4)):
                    right[pos+i] ^= rng.randrange(1,256)
        elif kind!="equal":
            right[pos+(width-1 if kind=="last" else 0)] ^= 255
        a = left[pos:pos+width]
        b = right[pos:pos+width]
        answer.append(1+(a>b)-(a<b))
    v = vector(f"{width}-{kind}","byte_compare",left,bytes(right),
               offset=start,n=width,needle=stride//16-1)
    return v,bytes(answer)


def programs():
    rows = [packet(w,k) for w in WIDTHS for k in KINDS]
    return {("prepared",v.label):(v,reply) for v,reply in rows}


def run(folder,cpu):
    windows = folder/"windows-run"
    root = folder/"edges"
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
