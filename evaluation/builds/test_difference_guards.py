"""Verify the guarded difference timing pairs and session counters."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import statistics
import unittest

from evaluation.builds import difference_guards as experiment
from evaluation.builds import divisor_guards


ROOT = Path(__file__).resolve().parent/"history/difference_guards"


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def summary(rows):
    result = {}
    images = {}
    for mode in ("process", "incremental"):
        for case, i, order in experiment.schedule():
            if not i:
                times = {"previous": [], "current": []}
                continue
            for rank, tool in enumerate(order):
                row = next(rows, None)
                expected = [mode, case, str(i), str(rank), tool]
                if not row or row[:5] != expected or len(row) != 8:
                    raise ValueError("missing or reordered build")
                ns, queries, image = row[5:]
                if int(ns) <= 0 or len(bytes.fromhex(image)) != 32:
                    raise ValueError("invalid timing or digest")
                if images.setdefault((case, i), image) != image:
                    raise ValueError("mismatched image")
                count = 2 if tool == "previous" and case != "control" else 0
                if queries != (str(count) if mode == "incremental" else ""):
                    raise ValueError("unexpected query count")
                times[tool].append(int(ns))
            if i == experiment.ROUNDS:
                before, after = times["previous"], times["current"]
                result[f"{mode}/{case}"] = {
                    "previous_median_ns": statistics.median(before),
                    "current_median_ns": statistics.median(after),
                    "current_faster": sum(b < a for a, b in zip(before, after)),
                }
    if next(rows, None) is not None:
        raise ValueError("trailing build")
    return result


class DifferenceGuards(unittest.TestCase):
    def test_evidence(self):
        meta = json.loads((ROOT/"run.json").read_text())
        self.assertIs(meta["scored"], False)
        path = ROOT/"timings.csv"
        self.assertEqual(digest(path), meta["csv_sha256"])
        self.assertEqual(digest(experiment.__file__), meta["runner_sha256"])
        self.assertEqual(digest(divisor_guards.__file__), meta["session_runner_sha256"])
        with path.open(newline="") as data:
            reader = csv.reader(data)
            self.assertEqual(next(reader), experiment.HEADER)
            rows = list(reader)
        self.assertEqual(len(rows), 480)
        self.assertEqual(summary(iter(rows)), meta["summary"])
        for index, value in ((3, "2"), (5, "0"), (6, "1"), (7, "0"*64)):
            edited = rows[0].copy()
            edited[index] = value
            with self.assertRaises(ValueError):
                summary(iter([edited, *rows[1:]]))
        with self.assertRaises(ValueError):
            summary(iter(rows[:-1]))
