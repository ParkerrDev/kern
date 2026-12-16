"""Rebuild the paired ratios and order statistic intervals from local observations."""
from argparse import ArgumentParser
from collections import defaultdict
import csv
import json
from pathlib import Path
from statistics import median
import sys

from evaluation.tracked.run import HERE, WARMUP, CASES


def rows(data):
    groups = defaultdict(list)
    for label, order, *measurements in data["trials"][WARMUP*len(CASES):]:
        groups[label].append(dict(zip(order, measurements, strict=True)))
    for key in sorted(groups):
        for i, metric in enumerate(data["columns"]):
            series = {name: [sample[name][i] for sample in groups[key]]
                      for name in ("metal", "blood", "git")}
            for peer in ("blood", "git"):
                pairs = list(zip(series["metal"], series[peer], strict=True))
                ratios = sorted(a/b for a, b in pairs)
                yield (key, metric, peer, median(series["metal"]), median(series[peer]),
                       sum(a < b for a, b in pairs), median(ratios), ratios[4], ratios[-5])


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=HERE)
    folder = parser.parse_args().directory
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["session", "case", "metric", "peer", "metal_median", "peer_median",
                     "metal_lower_pairs", "median_paired_ratio", "lower", "upper"])
    for session in (1, 2, 3, 4):
        for row in rows(json.loads((folder/f"run{session}.json").read_text())):
            writer.writerow([session, *(round(x, 8) if isinstance(x, float) else x for x in row)])
