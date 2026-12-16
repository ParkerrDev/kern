"""Print measured medians and paired intervals, excluding the two warmups."""
from collections import defaultdict
import csv
import json
from statistics import median
import sys

from evaluation.gzip_search.run import FILES, FLAGS, HERE, WARMUP


def rows(data):
    groups = defaultdict(list)
    for key, order, *sample in data["trials"][WARMUP*len(FILES):]:
        groups[key].append(dict(zip(order, sample, strict=True)))
    for key in FILES:
        for i, metric in enumerate(data["columns"]):
            peer = [r["blood"][i] for r in groups[key]]
            for build in FLAGS:
                metal = [r[build][i] for r in groups[key]]
                ratios = sorted(m/b for m, b in zip(metal, peer, strict=True))
                yield (key, metric, build, median(metal), median(peer),
                       sum(x < 1 for x in ratios), median(ratios), ratios[4], ratios[-5])


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["session", "case", "metric", "build", "metal", "blood",
                     "metal_lower_pairs", "median_paired_ratio", "lower", "upper"])
    for j in (1, 2):
        for row in rows(json.loads((HERE/f"run{j}.json").read_text())):
            writer.writerow([j, *(round(x, 6) if isinstance(x, float) else x for x in row)])
