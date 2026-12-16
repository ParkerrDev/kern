"""Validate every attempt in the shared-host cluster comparison."""
import csv
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import unittest

from evaluation.builds.cluster_check import HEADER, TOOLS, schedule
from evaluation.builds.cluster_replay import compare, SOURCE

ROOT = Path(__file__).resolve().parent / "history/cluster"


def summarize(rows):
    times = {name: [] for name in TOOLS}
    failures = []
    for block, order in enumerate(schedule()):
        for position, name in enumerate(order):
            row = next(rows, None)
            if not row or row[:3] != [str(block), str(position), name] or len(row) != 5:
                raise ValueError("missing or reordered measurement")
            elapsed = int(row[3])
            if elapsed < 1:
                raise ValueError("invalid elapsed time")
            if row[4] != "ok":
                failures.append([block, name, row[4]])
            elif block:
                times[name].append(elapsed)
    if next(rows, None) is not None:
        raise ValueError("trailing sample")
    return {k: [len(v), median(v)] for k, v in times.items()}, failures


class Cluster(unittest.TestCase):
    def test_record(self):
        meta = json.loads((ROOT / "run.json").read_text())
        self.assertIs(meta["scored"], False)
        self.assertIn(SOURCE, meta["files"])
        for name, digest in meta["files"].items():
            self.assertEqual(sha256(Path(name).read_bytes()).hexdigest(), digest)
        with (ROOT / "timings.csv").open(newline="") as stream:
            reader = csv.reader(stream)
            self.assertEqual(tuple(next(reader)), HEADER)
            rows = list(reader)
        summary, failures = summarize(iter(rows))
        self.assertEqual(failures, [[2, "fold", "E38"]])
        self.assertEqual(summary, meta["successful_checks_and_median_ns"])
        for bad in (rows[1:], rows[:-1], rows[::-1], rows + rows[:1]):
            with self.assertRaises(ValueError):
                summarize(iter(bad))

    def test_transcript(self):
        current = (ROOT / "current.smt2").read_bytes()
        old, fold = [(ROOT / name).read_bytes() for name in ("previous.smt2", "fold.smt2")]
        compare(old, fold, current)
        for bad in (current[:-1], current.replace(b"(Inv 0 0)", b"true"), current + b"(check-sat)\n"):
            with self.assertRaises(ValueError):
                compare(old, fold, bad)
