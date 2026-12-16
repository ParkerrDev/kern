"""Display costs and within-block ratios for each palindrome comparison."""
import json
from statistics import median

from evaluation.streaks.summary import times
from .study import HERE, TASK

SIZES = dict(Build=1, Startup=1, Single=1, Batch=256, Large=4096)


def contrast(data, name, other, phase):
    a = times(data, TASK, phase, name)
    b = times(data, TASK, phase, other)
    ratios = sorted(a[k]/b[k] for k in a)
    return median(ratios), ratios[1], ratios[-2], sum(x < 1 for x in ratios)


if __name__ == "__main__":
    for stem, variant in (("result", "runs"), ("compact", "short")):
        sessions = [json.loads((HERE / f"{stem}{s}.json").read_text()) for s in (1, 2)]
        for name, record in sessions[0]["programs"][TASK].items():
            costs = []
            for phase, n in SIZES.items():
                values = [median(times(d, TASK, phase, name).values())/n/1000 for d in sessions]
                places = 3 if n > 1 else 0
                costs.append(" / ".join(f"{v:.{places}f}" for v in values))
            print("|", name, "|", record["tokens"], "|", record["bytes"], "|", " | ".join(costs), "|")
        for phase in SIZES:
            for other in ("steps.kn", variant+".c", variant+".go"):
                for i, data in enumerate(sessions, 1):
                    mid, low, high, wins = contrast(data, variant+".kn", other, phase)
                    print(phase, other, i, f"{mid:.4f} ({low:.4f} to {high:.4f})", wins)
