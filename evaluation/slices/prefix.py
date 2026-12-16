"""Compare prefix calls with the earlier four-byte searches and field controls."""
from functools import partial
import json
from pathlib import Path
import sys
import tempfile

from evaluation.centers import run as paired
from evaluation.field.run import source
from evaluation.tails.summary import compare
from .run import HERE, controls
from .summary import cost

TASKS = ("period", "border")
NAMES = ("prefix.kn", "four.kn", "four.c", "four.go", "scan.c", "scan.go")


def sources(task, folder):
    for name in NAMES:
        path = {"scan.c": source(task, "C"), "scan.go": source(task, "Go")}.get(name)
        (folder / name).write_bytes((path or HERE / task / name).read_bytes())


def order(task):
    return partial(paired.schedule, names=NAMES, study="prefix/"+task)


def summary():
    for task in TASKS:
        for session in (1, 2):
            r = json.loads((HERE / task / f"prefix{session}.json").read_text())
            print(task, session, "tokens bytes 256 4096")
            for name in NAMES:
                p = r["programs"][name]
                print(name, p["tokens"], p["bytes"], *(round(cost(r, name, n), 4) for n in (256, 4096)))
            print("inputs control median second eleventh lower")
            for size in (256, 4096):
                for name in NAMES[1:]:
                    print(size, name, *(round(v, 4) for v in compare(r, size, NAMES[0], name)))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        summary()
    elif sys.argv[1] in TASKS:
        target = sys.argv.pop(1)
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            sources(target, Path(tmp))
            paired.run(__doc__, Path(tmp), NAMES, target, controls(target), order(target))
    else:
        raise SystemExit("choose period or border, or omit arguments for the summary")
