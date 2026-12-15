"""Replay the published build comparisons and verify the paired observations."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import random
import statistics
import unittest

from evaluation.builds import divisor_guards as experiment


ROOT = Path(__file__).resolve().parent/"history/divisor_guards"


def summary(rows):
    rng = random.Random(experiment.SEED)
    result = {}
    images = {}
    for mode in ("process", "incremental"):
        rng.seed(experiment.SEED)
        for case in experiment.CASES:
            key = f"{mode}/{case}"
            times = {"previous": [], "current": []}
            order = [False, True]*(experiment.ROUNDS//2)
            rng.shuffle(order)
            for index, reverse in enumerate(order, 1):
                for pos, name in enumerate(reversed(times) if reverse else times):
                    row = next(rows, None)
                    expected = (mode, case, str(index), str(pos), name)
                    if not row or tuple(row[:5]) != expected or len(row) != 8:
                        raise ValueError("incomplete or reordered pair")
                    ns, queries, image = row[5:]
                    if int(ns) <= 0 or len(bytes.fromhex(image)) != 32:
                        raise ValueError("invalid observation")
                    if images.setdefault((case, index), image) != image:
                        raise ValueError("different executable")
                    count = 2 if name == "previous" and case != "positive" else 0
                    if queries != (str(count) if mode == "incremental" else ""):
                        raise ValueError("unexpected solver count")
                    times[name].append(int(ns))
            result[key] = {n+"_median_ns": statistics.median(t) for n, t in times.items()}
            result[key]["current_faster"] = sum(b < a for a, b in zip(times["previous"], times["current"]))
    if next(rows, None) is not None:
        raise ValueError("trailing observations")
    return result


class DivisorGuards(unittest.TestCase):
    def test_evidence(self):
        meta = json.loads((ROOT/"run.json").read_text())
        self.assertIs(meta["scored"], False)
        path = ROOT/"timings.csv"
        self.assertEqual(sha256(path.read_bytes()).hexdigest(), meta["csv_sha256"])
        self.assertEqual(sha256(Path(experiment.__file__).read_bytes()).hexdigest(), meta["runner_sha256"])
        with path.open(newline="") as data:
            reader = csv.reader(data)
            self.assertEqual(next(reader), "mode case round order tool ns queries sha256".split())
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
