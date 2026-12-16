"""Session costs and paired elapsed ratios. Smaller values favor the first name."""
import argparse
import json
from statistics import median

from .run import FILL_NAMES, FILL_PHASES, HERE, NAMES, PHASES, TASKS

SCALE = dict(Build=1e6, Startup=1e3, Single=1e3, Batch=256e3, Large=4096e3)


def report(session, stem="run"):
    return json.loads((HERE / f"{stem}{session}.json").read_text())


def times(data, task, phase, name):
    rows = {k: ns for t, p, k, label, ns, *_ in data["runs"]
            if (t, p, label) == (task, phase, name) and k >= 0}
    phases = FILL_PHASES if "prior" in data else PHASES
    return [rows[k] for k in range(phases[phase])]


def compare(data, task, phase, first, second):
    a, b = (times(data, task, phase, name) for name in (first, second))
    ratios = sorted(x/y for x, y in zip(a, b, strict=True))
    return median(ratios), ratios[1], ratios[-2], sum(r < 1 for r in ratios)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    for study in ("fill", "update", "paired"):
        group.add_argument("--"+study, dest="study", action="store_const", const=study,
                           help=f"show the {study} compiler comparison")
    args = parser.parse_args()
    names = FILL_NAMES.values() if args.study else NAMES
    for session in (1, 2):
        data = report(session, args.study or "run")
        for task in TASKS:
            print(task, session, "tokens bytes build_ms startup_us single_us batch_us/input large_us/input")
            for name in names:
                p = data["programs"][task][name]
                print(name, p["tokens"], p["bytes"],
                      *(round(median(times(data, task, ph, name))/SCALE[ph], 4) for ph in PHASES))
            print("phase fast.kn/peer median second penultimate lower")
            for ph in PHASES:
                for peer in names:
                    if peer != "fast.kn":
                        print(ph, peer, *(round(x, 4) for x in compare(data, task, ph, "fast.kn", peer)))
