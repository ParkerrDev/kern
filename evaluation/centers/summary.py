"""Median elapsed microseconds per argument by size and session."""
import json
from pathlib import Path
from statistics import median

HERE = Path(__file__).parent


def summarize(report):
    for name, program in report["programs"].items():
        values = [median(ns/n/1000 for n, block, p, ns, *_ in report["runs"]
                         if block >= 0 and p == name and n == size) for size in (256, 4096)]
        print(name, program["tokens"], *(round(t, 4) for t in values))


if __name__ == "__main__":
    for file in sorted(HERE.glob("centers*.json")):
        print(file.name, "tokens 256 4096")
        summarize(json.loads(file.read_text()))
