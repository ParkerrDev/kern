"""Measure the Rune cluster checker in balanced blocks, retaining failed checks."""
import argparse
import csv
import itertools
import os
from pathlib import Path
import random
import re
import subprocess
import time

SOURCE = "rune/field/cluster.kn"
TOOLS = ("previous", "fold", "current")
HEADER = ("block", "position", "tool", "elapsed_ns", "status")


def schedule():
    orders = list(itertools.permutations(TOOLS)) * 2
    random.Random(381601).shuffle(orders)
    yield TOOLS
    yield from orders


def collect(tools, path):
    if len(os.sched_getaffinity(0)) != 1:
        raise ValueError("pin to one CPU")
    with path.open("x", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(HEADER)
        for block, order in enumerate(schedule()):
            for position, name in enumerate(order):
                start = time.monotonic_ns()
                result = subprocess.run([tools[name], "check", SOURCE],
                                        capture_output=True, timeout=30)
                elapsed = time.monotonic_ns() - start
                code = re.search(rb"\bE[0-9]+\b", result.stderr)
                if result.returncode and not code:
                    raise ValueError(result.stderr[:256])
                status = code.group().decode() if result.returncode else "ok"
                writer.writerow((block, position, name, elapsed, status))
                out.flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("fold", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    collect(dict(previous=args.previous.resolve(), fold=args.fold.resolve(),
                 current="./kern"), args.output)
