"""Paired wall times for fresh check processes, including solver startup."""
import argparse
import csv
import os
from pathlib import Path
import random
import statistics
import subprocess
import time

from evaluation.builds.call_ranges import CASES

HEADER = "source pair first previous_ns current_ns".split()
PAIRS = 20


def schedule():
    rng = random.Random(2768)
    for source, *_ in CASES:
        order = ["previous", "current"]*(PAIRS//2)
        rng.shuffle(order)
        for pair, first in enumerate(["previous", *order]):
            yield source, pair, first


def collect(previous):
    for source, pair, first in schedule():
        tools = [previous.resolve(), "./kern"]
        if first == "current":
            tools.reverse()
        elapsed = []
        for tool in tools:
            start = time.monotonic_ns()
            subprocess.run([tool, "check", source], capture_output=True, check=True, timeout=30)
            elapsed.append(time.monotonic_ns()-start)
        if first == "current":
            elapsed.reverse()
        if pair:
            yield source, pair, first, *elapsed


def summarize(rows):
    for source, pair, first in schedule():
        if not pair:
            old, new = [], []
            continue
        row = next(rows, None)
        if not row or row[:3] != [source, str(pair), first]:
            raise ValueError("missing or reordered sample")
        a, b = map(int, row[3:])
        if min(a, b) <= 0:
            raise ValueError("invalid time")
        old.append(a)
        new.append(b)
        if pair == PAIRS:
            wins = sum(x > y for x, y in zip(old, new))
            yield source, statistics.median(old), statistics.median(new), wins
    if next(rows, None) is not None:
        raise ValueError("trailing sample")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--previous", type=Path, help="collect a new run with this baseline")
    args = parser.parse_args()
    if args.previous:
        if len(os.sched_getaffinity(0)) != 1:
            parser.error("pin to one CPU")
        rows = list(collect(args.previous))
        with args.csv.open("x", newline="") as out:
            writer = csv.writer(out, lineterminator="\n")
            writer.writerow(HEADER)
            writer.writerows(rows)
    with args.csv.open(newline="") as data:
        reader = csv.reader(data)
        if next(reader) != HEADER:
            raise ValueError("unexpected columns")
        for row in summarize(reader):
            print(*row)


if __name__ == "__main__":
    main()
