"""Paired held/table ratios and marginal microseconds per input."""
import json
from statistics import median

from evaluation.centers.summary import summarize
from .run import HERE


def ratios(report, size, ext):
    times = {(name, k): ns for n, k, name, ns, *_ in report["runs"] if n == size and k >= 0}
    return sorted(times["held."+ext, k] / times["table."+ext, k] for k in range(12))


if __name__ == "__main__":
    for session in (1, 2):
        report = json.loads((HERE / f"held{session}.json").read_text())
        print(session, "tokens 256 4096")
        summarize(report)
        print("size language median second eleventh lower")
        for size in (256, 4096):
            for ext in ("kn", "c", "go"):
                r = ratios(report, size, ext)
                print(size, ext, *(round(x, 4) for x in (median(r), r[1], r[-2])), sum(x < 1 for x in r))
