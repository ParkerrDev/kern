"""Summarize paired wall times with the original block order intact."""
import json
from statistics import median

from evaluation.centers.runs.summary import SIZES
from evaluation.streaks.summary import times
from .run import HERE, TASKS


def read(i, stem="session"):
    return json.loads((HERE / f"{stem}{i}.json").read_text())


def paired(data, task, phase, name):
    a = times(data, task, phase, "candidate.kn")
    b = times(data, task, phase, name)
    ratios = sorted(a[k]/b[k] for k in a)
    return median(ratios), ratios[1], ratios[-2], sum(x < 1 for x in ratios)


def report(stem, tasks):
    sessions = [read(1, stem), read(2, stem)]
    for task in tasks:
        print(task)
        for name, record in sessions[0]["programs"][task].items():
            costs = []
            for phase, n in SIZES.items():
                values = [median(times(d, task, phase, name).values())/n/1000 for d in sessions]
                places = 3 if n > 1 else 0
                costs.append(" / ".join(f"{v:.{places}f}" for v in values))
            print("|", name, "|", record["tokens"], "|", record["bytes"], "|", " | ".join(costs), "|")
            if name != "candidate.kn":
                for phase in SIZES:
                    for i, d in enumerate(sessions, 1):
                        mid, lo, hi, wins = paired(d, task, phase, name)
                        print(phase, name, i, f"{mid:.4f} ({lo:.4f} to {hi:.4f})", wins)


if __name__ == "__main__":
    report("session", TASKS)
    report("vector", ("variation",))
