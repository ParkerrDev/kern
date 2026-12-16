"""Report launch-inclusive medians and the spread of matched mask/scan ratios."""
import json
from statistics import median

from evaluation.centers.summary import summarize
from .run import HERE


def compare(report, size, numerator, denominator):
    times = {(name, k): ns for n, k, name, ns, *_ in report["runs"] if n == size and k >= 0}
    ratios = sorted(times[numerator, k] / times[denominator, k] for k in range(12))
    return median(ratios), ratios[1], ratios[-2], sum(x < 1 for x in ratios)


if __name__ == "__main__":
    for session in (1, 2):
        report = json.loads((HERE / f"tails{session}.json").read_text())
        print(session, "tokens 256 4096")
        summarize(report)
        print("size numerator denominator median second eleventh lower")
        for size in (256, 4096):
            pairs = [("mask."+ext, "scan."+ext) for ext in ("kn", "c", "go")]
            for a, b in pairs + [("mask.kn", "mask.c"), ("mask.kn", "mask.go")]:
                print(size, a, b, *(round(x, 4) for x in compare(report, size, a, b)))
