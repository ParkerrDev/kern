"""Report paired time ratios by session, with the second and penultimate observations."""
import json
from statistics import median

from evaluation.arithmetic.run import PHASES
from .run import HERE, RUNS, TASKS


def report(study, session):
    return json.loads((HERE / f"{study}{session}.json").read_text())


def times(data, task, phase, name):
    return {k: wall for t, p, k, n, wall, *_ in data["runs"]
            if (t, p, n) == (task, phase, name) and k >= 0}


def paired(data, task, phase, other):
    a = times(data, task, phase, "fast.kn")
    b = times(data, task, phase, other)
    ratios = sorted(v/b[k] for k, v in a.items())
    return median(ratios), ratios[1], ratios[-2], sum(x < 1 for x in ratios)


if __name__ == "__main__":
    for study, tasks, control in (("reset", TASKS, "prior.kn"), ("source", RUNS, "base.kn")):
        for session in (1, 2):
            data = report(study, session)
            for task in tasks:
                print(study, session, task)
                for name, meta in data["programs"][task].items():
                    values = [median(times(data, task, ph, name).values())/1000/n
                              for ph, n in zip(PHASES, (1, 1, 1, 256, 4096), strict=True)]
                    print(name, meta["tokens"], meta["bytes"], *(f"{v:.4f}" for v in values))
                for ph in PHASES:
                    for name in (control, "fast.c", "fast.go"):
                        mid, lo, hi, wins = paired(data, task, ph, name)
                        print(task, ph, name, f"{mid:.3f} ({lo:.3f} to {hi:.3f})", wins)
