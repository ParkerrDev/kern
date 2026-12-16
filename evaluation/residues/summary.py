"""Per-session costs and matched within-block time ratios."""
import json
from statistics import median

from evaluation.signals.summary import SIZES, times
from .run import HERE, NAMES, TASKS


def read(session, stem="run"):
    return json.loads((HERE / f"{stem}{session}.json").read_text())


def paired(data, task, phase, peer, target="new.kn"):
    a, b = (times(data, task, phase, name) for name in (target, peer))
    ratios = sorted(a[k]/b[k] for k in a)
    return median(ratios), ratios[1], ratios[-2], sum(x < 1 for x in ratios)


def builds(data, task, name):
    return [r[-1] for r in data["runs"] if r[:2] == [task, "Build"] and r[3] == name]


def report(stem, tasks):
    sessions = [read(i, stem) for i in (1, 2)]
    for task in tasks:
        print(task)
        programs = sessions[0]["programs"]
        records = programs[task] if task in programs else programs
        for name in NAMES:
            costs = []
            for phase, n in SIZES.items():
                values = [median(times(d, task, phase, name).values())/n/1000 for d in sessions]
                places = 3 if n > 1 else 0
                costs.append(" / ".join(f"{v:.{places}f}" for v in values))
            sizes = sorted({size for d in sessions for _, size in builds(d, task, name)})
            print("|", name, "|", records[name]["tokens"],
                  "|", " / ".join(map(str, sizes)), "|", " | ".join(costs), "|")
            if name != "new.kn":
                for phase in SIZES:
                    results = [paired(d, task, phase, name) for d in sessions]
                    print(phase, name, *(f"{mid:.4f} ({lo:.4f} to {hi:.4f}) {wins}"
                                         for mid, lo, hi, wins in results))


if __name__ == "__main__":
    report("run", TASKS)
    report("jump", ("josephus",))
