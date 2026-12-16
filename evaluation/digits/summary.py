"""Compare each candidate with the three controls and both matched peers."""
import json
from statistics import median

from evaluation.arithmetic.run import PHASES
from evaluation.streaks.summary import times
from .run import HERE, TASKS
from . import local


def report(study, session):
    return json.loads((HERE / f"{study}{session}.json").read_text())


def paired(data, task, phase, candidate, other):
    a = times(data, task, phase, candidate)
    b = times(data, task, phase, other)
    ratios = sorted(v/b[k] for k, v in a.items())
    return median(ratios), ratios[1], ratios[-2], sum(x < 1 for x in ratios)


if __name__ == "__main__":
    for study, tasks, candidate in (("run", TASKS, "fast.kn"), ("local", local.TASKS, "local.kn")):
        for session in (1, 2):
            data = report(study, session)
            for task in tasks:
                print(study, session, task)
                programs = data["programs"][task]
                for name, meta in programs.items():
                    values = [median(times(data, task, ph, name).values())/1000/n
                              for ph, n in zip(PHASES, (1, 1, 1, 256, 4096), strict=True)]
                    print(name, meta["tokens"], meta["bytes"], *(f"{v:.4f}" for v in values))
                for ph in PHASES:
                    for name in programs:
                        if name != candidate:
                            mid, lo, hi, wins = paired(data, task, ph, candidate, name)
                            print(task, ph, name, f"{mid:.3f} ({lo:.3f} to {hi:.3f})", wins)
