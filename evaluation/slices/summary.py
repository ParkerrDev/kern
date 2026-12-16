"""Session medians in microseconds per argument and paired time ratios."""
import json
from statistics import median

from evaluation.tails.summary import compare
from .run import HERE, STUDIES, names


def records(study, session):
    return json.loads((HERE / f"{study}-{session}.json").read_text())


def cost(report, name, size):
    return median(ns/size/1000 for n, k, p, ns, *_ in report["runs"]
                  if n == size and k >= 0 and p == name)


if __name__ == "__main__":
    for study, (_, form) in STUDIES.items():
        for session in (1, 2):
            r = records(study, session)
            print(study, session, "tokens bytes 256 4096")
            for name in names(form):
                p = r["programs"][name]
                print(name, p["tokens"], p["bytes"], *(round(cost(r, name, n), 4) for n in (256, 4096)))
            print("size numerator denominator median second eleventh lower")
            for size in (256, 4096):
                pairs = [(form+"."+ext, "scan."+ext) for ext in ("kn", "c", "go")]
                for a, b in pairs + [(form+".kn", form+"."+ext) for ext in ("c", "go")]:
                    print(size, a, b, *(round(x, 4) for x in compare(r, size, a, b)))
