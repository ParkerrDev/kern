"""Local, unscored time ratios for every measured tool and execution mode."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import re

from evaluation.blood import published
from evaluation.stats import positive, require
from evaluation.stats.timings import ratios

BENCH = published.ROOT/"bench"
PEERS = ("blood", "blood -j1", "rust", "rust -j1")
CASES = tuple(label for label, _, _ in [*published.grep_cases([]), *published.find_cases()])
FAMILY = tuple(f"{label} / {peer}" for label in CASES for peer in PEERS)


def validated(header, case, previous, variants=("kern", *PEERS)):
    """Every position in each randomized block must be present and successful."""
    label = case["case"]
    sides = case["sides"]
    expected = previous["sides"]["kern"]["output"]
    require(case["matched"] is True and previous["matched"] is True, f"{label} unmatched")
    require(set(sides) == set(variants), f"{label} wrong variants")
    for variant, side in sides.items():
        require(side["output"] == expected and side["exit"] == [0], f"{label} {variant} differs")
        require(len(side["samples"]) == header["runs"], f"{label} incomplete run")
    for block in range(header["runs"]):
        order = sorted(sides)
        random.Random(f"{header['seed']}/{block + header['warmup']}").shuffle(order)
        for position, variant in enumerate(order):
            sample = sides[variant]["samples"][block]
            require((sample["block"], sample["position"]) == (block, position), f"{label} changed order")
            require(sample["normalized"] == expected and sample["exit"] == 0, f"{label} failed output")
            require(re.fullmatch("[0-9a-f]{64}", sample["stdout_sha256"]), f"{label} missing digest")
            positive(sample["wall_ns"])


def observations(rows, reference):
    header, *cases = rows
    require((header["corpus_sha256"], header["tree_files"]) == published.CORPUS, "different inputs")
    require(header["big_entries"] == reference[0]["big_entries"], "different directory tree")
    for variant, (_, fingerprint) in published.BLOOD.items():
        require(header["binaries"][variant] == fingerprint, "unrecognized Blood executable")
    require(tuple(row["case"] for row in cases) == CASES, "incomplete comparison")
    require(tuple(row["case"] for row in reference[1:]) == CASES, "incomplete output reference")
    cells = {}
    for case, previous in zip(cases, reference[1:], strict=True):
        validated(header, case, previous)
        sides = case["sides"]
        for peer in PEERS:
            paired = zip(sides["kern"]["samples"], sides[peer]["samples"], strict=True)
            cells[f"{case['case']} / {peer}"] = [
                dict(block=str(k["block"]), candidate=k["wall_ns"], baseline=b["wall_ns"],
                     first="candidate" if k["position"] < b["position"] else "baseline",
                     candidate_ok=True, baseline_ok=True)
                for k, b in paired]
    return cells


def report(source):
    raw = source.read_bytes()
    reference = (BENCH/"blood-original.jsonl").read_bytes()
    cells = observations(list(map(json.loads, raw.splitlines())),
                         list(map(json.loads, reference.splitlines())))
    return dict(scored=False, units="ns", samples_sha256=hashlib.sha256(raw).hexdigest(),
                reference_sha256=hashlib.sha256(reference).hexdigest(),
                **ratios(cells, FAMILY, core=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    print(json.dumps(report(args.source), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
