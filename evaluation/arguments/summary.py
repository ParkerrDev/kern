"""Summarize paired field blocks without treating repeated launches as independent programs."""
import argparse
from collections import defaultdict
import gzip
import json
import math
from pathlib import Path
import random
from statistics import fmean, median

from evaluation.field.cases import GROUPS, TASKS
from evaluation.field.report import flips, holm
from .run import PHASES, NAMES

HERE = Path(__file__).parent
SCALE = {"Build": 1e6, "Startup": 1e3, "Single": 1e3, "Batch": 256e3, "Large": 4096e3}


def load(session, study="scan"):
    with gzip.open(HERE / f"{study}{session}.json.gz", "rt") as stream:
        return json.load(stream)


def samples(report):
    times = defaultdict(dict)
    for task, phase, block, name, wall, *_ in report["runs"]:
        if block >= 0:
            times[phase, name, task][block] = wall / SCALE[phase]
    return times


def ratios(times, phase, peer):
    for task in TASKS:
        base = times[phase, peer, task]
        yield median(v/base[i] for i, v in times[phase, "metal", task].items())


def summarize(times):
    results = []
    rng = random.Random(113897)
    draws = [rng.choices(range(8), k=8) for _ in range(10000)]
    for phase in PHASES:
        means = {p: fmean(median(times[phase, p, task].values()) for task in TASKS) for p in NAMES}
        for peer in ("prior", "gcc", "go"):
            logs = list(map(math.log, ratios(times, phase, peer)))
            groups = [fmean(x for x, t in zip(logs, TASKS, strict=True) if TASKS[t] == family)
                      for family in GROUPS]
            boot = sorted(math.exp(fmean(map(groups.__getitem__, d))) for d in draws)
            results.append(dict(phase=phase, peer=peer, means=means, wins=sum(x < 0 for x in logs),
                                ties=logs.count(0.0), ratio=math.exp(fmean(logs)),
                                low=boot[249], high=boot[9749], p=flips(groups)))
    holm(results, "p")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", action="store_true", help="show every within-task paired ratio")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--compact", action="store_true", help="compare two source forms")
    mode.add_argument("--shared", action="store_true", help="shared observer sensitivity check")
    args = parser.parse_args()
    for session in (1, 2):
        print("Session", session)
        study = "forms" if args.compact else "shared" if args.shared else "scan"
        times = samples(load(session, study))
        if args.tasks:
            print("phase task metal/prior metal/gcc metal/go")
            for phase in PHASES:
                cols = [ratios(times, phase, peer) for peer in ("prior", "gcc", "go")]
                for task, *values in zip(TASKS, *cols, strict=True):
                    print(phase, task, *(round(v, 5) for v in values))
            continue
        print("peer wins ties ratio low high adjusted_p")
        for row in summarize(times):
            if row["peer"] == "prior":
                print(row["phase"], {k: round(v, 4) for k, v in row["means"].items()})
            print(row["peer"], row["wins"], row["ties"],
                  *(round(row[k], 5) for k in ("ratio", "low", "high", "p_holm")))
