"""Check the replay's rejection paths and the saved timing pairs."""
import csv
import json
import unittest
from hashlib import sha256
from pathlib import Path

from evaluation.builds import call_ranges, time_call_ranges


ROOT = Path(__file__).resolve().parent/"history/call_ranges"


class CallRanges(unittest.TestCase):
    def test_context(self):
        prefix = b"(declare-const v_i Int)\n"
        query = b"(push)\n(assert (not (=> true (fits (+ v_i 1)))))\n(check-sat)\n(pop)\n"
        law = query.replace(b"(fits (+ v_i 1))", b"(>= v_i 0)")
        old = prefix + query + law
        self.assertEqual(call_ranges.compare(old, prefix + law), (2, 1, 0))
        for text in (prefix, law, prefix + law + law, prefix + query, old[:-1]):
            with self.assertRaises(ValueError):
                call_ranges.compare(old, text)

    def test_pairs(self):
        meta = json.loads((ROOT/"run.json").read_text())
        self.assertIs(meta["scored"], False)
        for path, digest in meta["files"].items():
            self.assertEqual(sha256(Path(path).read_bytes()).hexdigest(), digest)
        with (ROOT/"timings.csv").open(newline="") as stream:
            reader = csv.reader(stream)
            self.assertEqual(next(reader), time_call_ranges.HEADER)
            rows = list(reader)
        self.assertEqual(len(rows), 140)
        self.assertEqual([list(r) for r in time_call_ranges.summarize(iter(rows))], meta["summary"])
        for bad in (rows[1:], rows[:-1], rows[::-1], rows + rows[:1]):
            with self.assertRaises(ValueError):
                list(time_call_ranges.summarize(iter(bad)))
