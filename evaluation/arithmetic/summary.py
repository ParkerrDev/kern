"""Session costs and paired elapsed ratios. Smaller values favor the first name."""
import json
from statistics import median

from .run import HERE, NAMES, PHASES, TASKS

SCALE = dict(Build=1e6, Startup=1e3, Single=1e3, Batch=256e3, Large=4096e3)


def report(session):
    return json.loads((HERE / f"run{session}.json").read_text())


def times(data, task, phase, name):
    rows = {k: ns for t, p, k, label, ns, *_ in data["runs"]
            if (t, p, label) == (task, phase, name) and k >= 0}
    return [rows[k] for k in range(PHASES[phase])]


def compare(data, task, phase, first, second):
    a, b = (times(data, task, phase, name) for name in (first, second))
    ratios = sorted(x/y for x, y in zip(a, b, strict=True))
    return median(ratios), ratios[1], ratios[-2], sum(r < 1 for r in ratios)


if __name__ == "__main__":
    for session in (1, 2):
        data = report(session)
        for task in TASKS:
            print(task, session, "tokens bytes build_ms startup_us single_us batch_us/input large_us/input")
            for name in NAMES:
                p = data["programs"][task][name]
                print(name, p["tokens"], p["bytes"],
                      *(round(median(times(data, task, ph, name))/SCALE[ph], 4) for ph in PHASES))
            print("phase fast.kn/peer median second penultimate lower")
            for ph in PHASES:
                for peer in NAMES:
                    if peer != "fast.kn":
                        print(ph, peer, *(round(x, 4) for x in compare(data, task, ph, "fast.kn", peer)))
