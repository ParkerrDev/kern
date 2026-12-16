"""Reconstruct the measured scalar map probe independently of later decimal changes."""
import argparse
from pathlib import Path
import tempfile

from . import images, map_probe as study, map_writer as writer
from ..contract import require


def reader(source):
    start = b"\n.macro tx_probe32 miss\n"
    end = b"\n.purgem tx_probe32\n"
    require(source.count(start)==source.count(end)==1,"ambiguous map reader")
    first = source.index(start)
    return first,source.index(end,first)


def assemble(prior, current):
    a,b = reader(prior)
    c,d = reader(current)
    return prior[:a]+current[c:d]+prior[b:]


def build(root, prior, cpu):
    with study.configured(), tempfile.TemporaryDirectory(dir=root.parent) as tmp:
        path = Path(tmp)/writer.RUNTIME
        path.parent.mkdir(parents=True)
        path.write_bytes(assemble((prior/writer.RUNTIME).read_bytes(),
                                  (images.PROJECT/writer.RUNTIME).read_bytes()))
        writer.build(root,prior,Path(tmp))
        study.describe(root)
        if cpu is not None:
            writer.collect(root,cpu)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--work",type=Path,required=True)
    cli.add_argument("--prior",type=Path,required=True)
    cli.add_argument("--cpu",type=int,help="collect fresh samples after building")
    args = cli.parse_args()
    build(args.work.resolve(),args.prior.resolve(),args.cpu)
