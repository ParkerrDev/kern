"""Check adaptive byte comparisons on additional record layouts and data distributions."""
import argparse
import json
from pathlib import Path
import random

from . import argument_windows, digest, images, single_search
from .generate import vector
from ..contract import require

SEEDS = (30776369, 83587273)
WIDTHS = (127,129,191,239,273,335,383,384)
KINDS = ("scattered","sparse","changing","dense")


def packet(width,kind):
    require(width in WIDTHS and kind in KINDS,"unknown comparison layout")
    # Vary the base and leave an untouched gap after every record.
    rng = random.Random(3097253+width)
    stride = (width//16+1)*16
    start = rng.randrange(1,64)
    count = (1048576-start)//stride
    left = rng.randbytes(start+count*stride)
    right = bytearray(left)
    answer = bytearray([0])
    for i in range(count):
        pos = start+i*stride
        # Use the same signal and the same candidate positions for all
        # distributions. In the changing case only the first half varies.
        signal = rng.randrange(32)
        at = rng.randrange(width)
        changed = (kind=="dense" or kind=="scattered" and signal<24 or
                   kind=="sparse" and signal==0 or
                   kind=="changing" and 2*i<count and signal<16)
        if changed:
            right[pos+at] ^= 255
            if at+1<width:
                right[pos+at+1] = 255 if right[pos+at]<128 else 0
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
    root = folder/"groups"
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
