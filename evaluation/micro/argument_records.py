"""Exercise the same prepared comparison programs on longer batches."""
import argparse
import json
from pathlib import Path
import random

from . import argument_windows, digest, images, single_search, window_comparisons
from .generate import vector
from ..contract import require

SEEDS = (25333661, 99834149)
WIDTHS = (8,16,32,64,128,256)
LONG = ((8192,512,207,1984), *((8192,256,i,3968) for i in (242,243,244)))


def records(width,mixed):
    stride = max(16,width)
    count = 1048576//stride
    rng = random.Random(891703+width)
    a = rng.randbytes(count*stride)
    b = bytearray(a)
    reply = bytearray([0])
    for start in range(0,len(a),stride):
        if mixed and rng.randrange(4):
            at = start+rng.randrange(width)
            b[at] ^= 255
        x,y = a[start:start+width],b[start:start+width]
        reply.append(1+(x>y)-(x<y))
    label = f"{width}-"+("mixed" if mixed else "equal")
    return vector(label,"byte_compare",a,bytes(b),n=width,needle=stride//16-1),bytes(reply)


def programs():
    batch = [records(w,mix) for w in WIDTHS for mix in (False,True)]
    batch.extend(window_comparisons.payload(*case) for case in LONG)
    return {("prepared",v.label):(v,reply) for v,reply in batch}


def run(folder,cpu):
    windows = folder/"windows-run"
    root = folder/"records"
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
