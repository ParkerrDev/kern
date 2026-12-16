"""Keep the independent batches separate and compute within-block ratios."""
import json
from statistics import median

from evaluation.signals.summary import SIZES, times
from .run import HERE, TASK


def archive(stem, session):
    return json.loads((HERE / f"{stem}{session}.json").read_text())


def paired(data, phase, a, b):
    left, right = [times(data, TASK, phase, name) for name in (a, b)]
    ratios = sorted(left[k]/right[k] for k in left)
    return median(ratios), ratios[1], ratios[-2], sum(x < 1 for x in ratios)


def report(stem):
    sessions = [archive(stem, i) for i in (1, 2)]
    for name, record in sessions[0]["programs"][TASK].items():
        costs = []
        for phase, n in SIZES.items():
            values = [median(times(d, TASK, phase, name).values())/n/1000 for d in sessions]
            places = 3 if n > 1 else 0
            costs.append(" / ".join(f"{v:.{places}f}" for v in values))
        print("|", name, "|", record["tokens"], "|", record["bytes"], "|", " | ".join(costs), "|")
        for form in ("shared.kn", "inline.kn"):
            if form == name:
                continue
            for phase in SIZES:
                results = [paired(d, phase, form, name) for d in sessions]
                print(phase, form, name, *(f"{mid:.4f} ({lo:.4f} to {hi:.4f}) {wins}"
                                           for mid, lo, hi, wins in results))


if __name__ == "__main__":
    for study in ("run", "prior"):
        print(study)
        report(study)
