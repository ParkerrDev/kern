"""Validate constant placement trials and paired comparisons."""
import argparse
import json
from pathlib import Path
from statistics import median

from check_halfwords import paired
from hoist import BASE, COPIES, NAMES, SRC, modules, sources
from swizzle_report import COMPILER, PASSES, check_trials, measurements

ARCHIVE = SRC / "history/hoist"
EXPERIMENTS = {
    "Local": "c090cb46e6e18089eeb71520a7a311c989ee36d78f7844b9d28f7380dd57c453",
    "AS local": "7053ab6aee59bdc450ba18a661006db2531fc46f281396cd572002948f2704ee",
    "AS all": "6cdca2ef23ad414542673eea86aae5ec7596d2fc735a76d222fcbe6b6e965fcd",
    "AS shift": "031723843017ea1483fa78de5e99b23986872ba3d44fe6a8582306628e03285d",
}
PAIRS = (("Local","Q15"), ("Local","AS local"), ("Local","AS all"), ("Local","Copy"),
         ("AS all","AS q15"), ("AS all","AS copy"), ("AS shift","AS relaxed"),
         ("Relaxed","AS shift"), ("Halfwords","AS halfwords"))


def tables(folder, hashes):
    inputs = sources()
    if folder.resolve() == ARCHIVE.resolve():
        inputs.update(COMPILER)

    def check(data, shape, digests):
        check_trials(data, shape, digests, inputs, NAMES)

    times, counts = [], []
    for shape, key, pooled, _ in measurements(folder, hashes, NAMES, check):
        values = [f"{median(pooled[name])/PASSES:.5f}" for name in NAMES]
        times.append("| " + " | ".join([shape, key, *values]) + " |")
        scores = [paired(pooled[a], pooled[b]) for a, b in PAIRS]
        counts.append("| " + " | ".join([shape, key, *scores]) + " |")
    for columns, rows in ((NAMES, times), ([a+" vs "+b for a,b in PAIRS], counts)):
        header = "| Frame | Engine | " + " | ".join(columns) + " |"
        rule = "| --- | --- |" + " ---: |"*len(columns)
        yield "\n".join([header, rule, *rows])


def published():
    old = json.loads(BASE.read_text())["sha256"]
    hashes = {**old, **EXPERIMENTS}
    hashes.update({copy:hashes[original] for copy, original in COPIES.items()})
    doc = (SRC / "hoist.md").read_text()
    if any(table not in doc for table in tables(ARCHIVE, hashes)):
        raise ValueError("Constant placement results changed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=ARCHIVE)
    args = cli.parse_args()
    _, hashes = modules()
    print(*tables(args.input, hashes), sep="\n\n")
