"""Report paired fresh batches separately from the five field phases."""
import argparse
import gzip
import json
from pathlib import Path
from statistics import median

from evaluation.arithmetic.summary import SCALE, times
from .direct import BLOCKS, STUDIES, phases

PEERS = ("prior.kn", "fast.c", "fast.go")
HERE = Path(__file__).parent


def load(session, study="direct"):
    with gzip.open(HERE / f"{study}{session}.json.gz", "rt") as stream:
        return json.load(stream)


def paired(data, task, phase, peer):
    costs = {(k, label): ns for t, p, k, label, ns, *_ in data["fresh"]
             if (t, p) == (task, phase) and k >= 0}
    ratios = sorted(costs[k, "fast.kn"]/costs[k, peer] for k in range(BLOCKS))
    return median(ratios), ratios[16], ratios[31], sum(r < 1 for r in ratios)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", choices=STUDIES, default="direct")
    study = parser.parse_args().study
    for session in (1, 2):
        data = load(session, study)
        print(session, "field task name tokens bytes build_ms startup_us single_us batch_us large_us")
        for task in STUDIES[study]:
            for name, item in data["programs"][task].items():
                print(task, name, item["tokens"], item["bytes"],
                      *(round(median(times(data, task, p, name))/unit, 5) for p, unit in SCALE.items()))
        print(session, "fresh task phase peer median 17th 32nd lower")
        for task in STUDIES[study]:
            for phase in phases(study, task):
                for peer in PEERS:
                    print(task, phase, peer, *(round(x, 5) for x in paired(data, task, phase, peer)))
