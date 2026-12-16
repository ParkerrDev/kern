"""Per-program medians and descriptive intervals over the chosen tasks."""
import json
from pathlib import Path
import random
from statistics import geometric_mean, mean, median

HERE = Path(__file__).parent
NAMES = ("prior", "metal", "c", "go")


def value(task, name, metric):
    if metric in ("full", "empty", "build"):
        return median(row[3] for row in task["runs"] if row[0] == metric and row[2] == name)
    return task["programs"][name][metric]


def interval(ratios):
    rng = random.Random(1007)
    sample = sorted(geometric_mean(rng.choices(ratios, k=len(ratios))) for _ in range(10000))
    return tuple(round(x, 4) for x in (geometric_mean(ratios), sample[249], sample[9749]))


def summarize(report):
    tasks = report["programs"]
    for metric in ("build", "empty", "full", "instructions", "bytes", "tokens"):
        rows = {name: [value(t, name, metric) for t in tasks.values()] for name in NAMES}
        print(metric, {name: round(mean(values), 5) for name, values in rows.items()})
        for name in ("prior", "c", "go"):
            ratios = [a/b for a, b in zip(rows["metal"], rows[name], strict=True)]
            print(name, sum(x < 1 for x in ratios), interval(ratios))
            if name == "c" and max(ratios) >= 1:
                print("open", [k for k, x in zip(tasks, ratios, strict=True) if x >= 1])


if __name__ == "__main__":
    for file in ("selection.json", "selection-repeat.json"):
        print(file)
        summarize(json.loads((HERE / file).read_text()))
