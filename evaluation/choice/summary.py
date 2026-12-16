"""Elapsed microseconds per argument and paired candidate/prior ratios."""
from collections import defaultdict
import json
from pathlib import Path
from statistics import median
import sys


def results(path):
    report = json.loads(path.read_text())
    groups = defaultdict(lambda: defaultdict(dict))
    for task, size, block, name, wall, *_ in report["runs"]:
        if block < 0:
            continue
        groups[(size, task)][name][block] = wall / size / 1000
    for key, times in sorted(groups.items()):
        paired = [wall/times["prior"][i] for i, wall in times["metal"].items()]
        paired.sort()
        yield (*key, *(median(times[k].values()) for k in ("prior", "metal", "gcc", "pomar")),
               median(paired), sum(t < 1 for t in paired), paired[2], paired[-3])


if __name__ == "__main__":
    for path in sys.argv[1:]:
        print(path, "size task prior metal gcc pomar ratio wins low high")
        for row in results(Path(path)):
            print(*[round(v, 4) if isinstance(v, float) else v for v in row])
