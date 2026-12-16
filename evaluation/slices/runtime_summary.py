"""Summarize launch-inclusive costs and matched time ratios by input count."""
import json

from evaluation.tails.summary import compare
from .run import HERE
from .runtime import SEARCHES
from .summary import cost


def report(session):
    return json.loads((HERE / f"runtime{session}.json").read_text())


def subset(data, study):
    return {"runs": [row[1:] for row in data["runs"] if row[0] == study]}


if __name__ == "__main__":
    for session in (1, 2):
        data = report(session)
        print("study session size prior metal gcc go | paired metal/peer median second eleventh lower")
        for study in SEARCHES:
            sample = subset(data, study)
            for size in (256, 4096):
                print(study, session, size, *(round(cost(sample, label, size), 4)
                                              for label in ("prior", "metal", "gcc", "go")))
                for peer in ("prior", "gcc", "go"):
                    print(peer, *(round(v, 4) for v in compare(sample, size, "metal", peer)))
