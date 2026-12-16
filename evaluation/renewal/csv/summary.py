"""Print separate field medians and paired ratios for each CSV workload."""
import gzip
import json
from statistics import median

from evaluation.arithmetic.summary import SCALE, times
from .run import BLOCKS, GROUPS, HERE, NAMES, SIZES, TASK


def load(session):
    with gzip.open(HERE / f"run{session}.json.gz", "rt") as stream:
        return json.load(stream)


def compare(data, group, size, peer):
    ns = {(k, name): elapsed for g, n, k, name, elapsed, *_ in data["batches"]
          if (g, n) == (group, size) and k >= 0}
    ratios = sorted(ns[k, "fast.kn"]/ns[k, peer] for k in range(BLOCKS))
    return median(ratios), ratios[16], ratios[-17], sum(x < 1 for x in ratios)


if __name__ == "__main__":
    sessions = [load(i) for i in (1, 2)]
    for name in NAMES:
        item = sessions[0]["programs"][TASK][name]
        cells = [" / ".join(f"{median(times(d, TASK, phase, name))/scale:.4f}" for d in sessions)
                 for phase, scale in SCALE.items()]
        print("|", name, "|", item["tokens"], "|", item["bytes"], "|", " | ".join(cells), "|")
    for group in GROUPS:
        for size in SIZES:
            for peer in NAMES:
                if peer != "fast.kn":
                    results = [compare(d, group, size, peer) for d in sessions]
                    print(group, size, peer, *(f"{m:.4f} ({a:.4f} to {b:.4f}) {w}"
                                              for m, a, b, w in results))
