"""Reuse the pinned paired Node experiment with the new driver manifests."""
import argparse
from contextlib import contextmanager
import os

import block_warmup as previous
import exit_runs as runs
import scan_report as r
from build import SRC
from counter_memory import identity

HERE = runs.probes.HERE/"warmup"
WIDTHS = {"one":"16","two":"32","aligned":"64","prefix":"512 to 639","large":"1024 to 1151",
          "around":"2032 to 2063","limit":"2048"}


def sources():
    return {**runs.sources(),**{name:identity((SRC/name).read_bytes()) for name in
                                ("block_warmup.py","exit_warmup.py")}}


@contextmanager
def experiment():
    # The earlier script is part of a published source fingerprint.
    # Point it at this study only for the duration of a synchronous call.
    saved = previous.runs,previous.HERE,previous.sources,previous.MODES,previous.BYTES
    try:
        previous.runs,previous.HERE,previous.sources = runs,HERE,sources
        previous.MODES,previous.BYTES = tuple(WIDTHS),WIDTHS
        yield previous
    finally:
        previous.runs,previous.HERE,previous.sources,previous.MODES,previous.BYTES = saved


def table(record):
    with experiment() as trial:
        return trial.table(record)


def validate(record,build,node):
    with experiment() as trial:
        trial.validate(record,build,node)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int,required=True)
    args = cli.parse_args()
    if args.cpu not in os.sched_getaffinity(0):
        cli.error("Supply an available CPU")
    build = r.read(runs.HERE/"builds.json")
    runs.study().controls(build)
    with experiment() as trial:
        trial.study(args.cpu,build)
    record = r.read(HERE/"runs.json")
    validate(record,build,build["versions"]["node"])
    print(table(record))
