"""Replay the paired check timings and verify the unchanged controls."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import unittest

from evaluation.builds import column_ranges as study


ROOT = Path(__file__).resolve().parent/"history/column_ranges"


class ColumnRanges(unittest.TestCase):
    def test_evidence(self):
        metadata = json.loads((ROOT/"run.json").read_text())
        self.assertIs(metadata["scored"], False)
        for path, digest in metadata["files"].items():
            self.assertEqual(sha256(Path(path).read_bytes()).hexdigest(), digest)
        with (ROOT/"timings.csv").open(newline="") as data:
            reader = csv.reader(data)
            self.assertEqual(next(reader), study.HEADER)
            rows = list(reader)
        self.assertEqual(len(rows), 210)
        self.assertEqual([list(row) for row in study.summary(iter(rows))], metadata["summary"])
        for broken in (rows[:-1], rows[1:], rows[::-1], rows + rows[:1]):
            with self.assertRaises(ValueError):
                list(study.summary(iter(broken)))
        changed = rows[0].copy()
        changed[3] = "0"
        with self.assertRaises(ValueError):
            list(study.summary(iter([changed, *rows[1:]])))

    def test_index_patterns(self):
        for limits in study.LIMITS.values():
            source = study.generated(limits)
            self.assertEqual(source.count("values[clamp("), 1000)
            for i, high in enumerate(limits):
                self.assertEqual(source.count(f"clamp(x,0,{high})"), len(range(i, 1000, len(limits))))
