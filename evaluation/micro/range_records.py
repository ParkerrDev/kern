"""Exercise new record layouts with different mismatch locations and transitions."""
import argparse
import json
from pathlib import Path
import random

from . import argument_windows, digest, images, single_search
from .generate import vector
from ..contract import require

SEEDS = (41021537,92959393)
WIDTHS = (383,384,401,433,471,509,512,513)
KINDS = ("head","escape","uniform","late","moving","equal")


def packet(width,kind):
    require(width in WIDTHS and kind in KINDS,"unknown range study case")
    rng = random.Random(8536931+width)
    stride = 16*((width+15)//16+rng.randrange(1,6))
    start = rng.randrange(1,128)
    count = (1048576-start)//stride
    left = rng.randbytes(start+count*stride)
    right = bytearray(left)
    answer = bytearray([0])
    for i in range(count):
        pos = start+i*stride
        # Keep the candidate positions identical across distributions.
        head = rng.randrange(64)
        anywhere = rng.randrange(width)
        late = width-128+rng.randrange(128)
        if kind=="escape":
            at = head if i<count//4 else late
        elif kind=="moving":
            at = anywhere if i<count//4 else head
        else:
            at = {"head":head,"uniform":anywhere,"late":late,"equal":None}[kind]
        if at is not None:
            first = pos+at
            right[first] ^= 255
            # A later byte can have the opposite order. Never write a gap.
            if at+1<width:
                right[first+1] = 255 if left[first]>right[first] else 0
        a,b = left[pos:pos+width],right[pos:pos+width]
        answer.append(1+(a>b)-(a<b))
    item = vector(f"{width}-{kind}","byte_compare",left,bytes(right),
                  offset=start,n=width,needle=stride//16-1)
    return item,bytes(answer)


def programs():
    inputs = (packet(w,k) for w in WIDTHS for k in KINDS)
    return {("prepared",v.label):(v,reply) for v,reply in inputs}


def run(folder,cpu):
    windows = folder/"windows-run"
    root = folder/"ranges"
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
