"""Report both sessions separately. Lower paired ratios favor promotion."""
from collections import defaultdict
import gzip
import json
from statistics import median

from .loops import HERE, NAMES, SIZES, eligible, order


def load(session):
    with gzip.open(HERE/f"loops{session}.json.gz", "rt") as stream:
        return json.load(stream)


def compare(data):
    groups = defaultdict(list)
    for task, size, k, _, *times in data["rows"]:
        if k < 0:
            continue
        row = dict(zip(order(data["session"], task, size, k), times, strict=True))
        for peer in NAMES:
            if peer != "metal":
                groups[task, size, peer].append(row["metal"]/row[peer])
    return {key: (median(v), sorted(v)[5], sorted(v)[-6], sum(x < 1 for x in v))
            for key, v in groups.items()}


if __name__ == "__main__":
    tasks = list(eligible())
    for session in (1, 2):
        stats = compare(load(session))
        for key, values in stats.items():
            print(session, *key, *(round(x, 5) for x in values))
        for size in SIZES:
            for name in NAMES:
                if name != "metal":
                    ratios = [stats[t, size, name][0] for t in tasks]
                    print("field subset", session, size, name,
                          round(median(ratios), 5), sum(x < 1 for x in ratios))
