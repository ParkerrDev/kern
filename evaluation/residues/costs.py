"""Summarize paired compiler sessions, excluding warmups."""
from statistics import median

from evaluation.arithmetic.summary import SCALE, compare, times
from evaluation.arithmetic.run import FILL_NAMES
from .quotient import TASKS
from .summary import read


if __name__ == "__main__":
    sessions = [read(i, "paired") for i in (1, 2)]
    for task in TASKS:
        for name in FILL_NAMES.values():
            info = sessions[0]["programs"][task][name]
            costs = [" / ".join(f"{median(times(d, task, phase, name))/scale:.3f}"
                                for d in sessions) for phase, scale in SCALE.items()]
            print("|", task, name, "|", info["tokens"], "|", info["bytes"], "|", " | ".join(costs), "|")
            if name != "fast.kn":
                for phase in SCALE:
                    ratios = [compare(d, task, phase, "fast.kn", name) for d in sessions]
                    print(phase, name, *(tuple(round(x, 4) for x in r) for r in ratios))
