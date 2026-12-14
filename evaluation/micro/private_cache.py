"""Local program timings with a private CPU feature byte on x86-64."""
import argparse
import os
from pathlib import Path

from . import byte_prefix, digest, images, single_search
from ..contract import require

SEEDS = (83148021, 27501173)
CASES = ((255,255), (256,127), (256,128), (317,151), (531,531), (1087,396),
         (2013,2013), (5041,253), (8191,437), (9127,9127), (32771,159), (131073,3609))


def programs():
    rows = [byte_prefix.payload(op,n,p) for op in ("byte_scan","byte_compare") for n,p in CASES]
    return {(mode,v.label):(v,answer) for mode in images.MODES for v,answer in rows}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    cli.add_argument("--prior",type=Path,required=True)
    cli.add_argument("--collect",type=int,metavar="CPU")
    args = cli.parse_args()
    if args.collect is not None:
        require(args.collect in os.sched_getaffinity(0),"timing CPU unavailable")
        args.folder.mkdir(parents=True)
        byte_prefix.build(args.folder,args.prior)
    inputs = programs()
    meta = byte_prefix.describe(args.folder,inputs,args.prior)
    meta["study"] = digest(Path(__file__).read_bytes())
    meta["modules"][single_search.__name__] = digest(Path(single_search.__file__).read_bytes())
    single_search.run(args.folder,inputs,SEEDS,meta,args.collect)


if __name__=="__main__":
    main()
