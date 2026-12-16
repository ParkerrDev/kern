"""Check source identities and all saved pairs for requirement narrowing."""
import csv
import json
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from evaluation.builds import preconditions, time_call_ranges


class Requirements(unittest.TestCase):
    def test_pairs(self):
        root = Path(__file__).resolve().parent / "history/preconditions"
        meta = json.loads((root / "run.json").read_text())
        self.assertIs(meta["scored"], False)
        self.assertEqual(set(meta["sources"]), {s for s, *_ in preconditions.CASES})
        for path, digest in (meta["files"] | meta["sources"]).items():
            self.assertEqual(sha256(Path(path).read_bytes()).hexdigest(), digest)
        with (root / "timings.csv").open(newline="") as stream:
            reader = csv.reader(stream)
            self.assertEqual(next(reader), time_call_ranges.HEADER)
            rows = list(reader)
        self.assertEqual(len(rows), 120)
        with patch.object(time_call_ranges, "CASES", preconditions.CASES):
            summary = list(time_call_ranges.summarize(iter(rows)))
            self.assertEqual([list(r) for r in summary], meta["summary"])
            for bad in (rows[1:], rows[:-1], rows[::-1], rows + rows[:1]):
                with self.assertRaises(ValueError):
                    list(time_call_ranges.summarize(iter(bad)))
