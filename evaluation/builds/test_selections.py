"""Replay the paired build summary, ordering, queries and image checks."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import unittest

from evaluation.builds import divisor_guards, selections


ROOT = Path(__file__).resolve().parent/"history/selections"


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


class SelectionBuilds(unittest.TestCase):
    def test_pairs(self):
        metadata = json.loads((ROOT/"run.json").read_text())
        self.assertIs(metadata["scored"], False)
        path = ROOT/"timings.csv"
        self.assertEqual(digest(path), metadata["csv_sha256"])
        self.assertEqual(digest(selections.__file__), metadata["runner_sha256"])
        self.assertEqual(digest(divisor_guards.__file__), metadata["session_runner_sha256"])
        with path.open(newline="") as data:
            reader = csv.reader(data)
            self.assertEqual(next(reader), selections.HEADER)
            rows = list(reader)
        self.assertEqual(len(rows), 600)
        self.assertEqual([list(r) for r in selections.summarize(iter(rows))], metadata["summary"])
        for i, field, value in [(0, 3, "1"), (0, 5, "0"), (300, 6, "1"), (0, 7, "ff"*32)]:
            changed = rows[i].copy()
            changed[field] = value
            with self.assertRaises(ValueError):
                list(selections.summarize(iter([*rows[:i], changed, *rows[i+1:]])))
        for corrupt in (rows[:-1], rows + rows[:1]):
            with self.assertRaises(ValueError):
                list(selections.summarize(iter(corrupt)))
