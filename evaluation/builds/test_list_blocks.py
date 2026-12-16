"""Verify the measured sources, control, timing order and summary."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import unittest

from evaluation.builds import list_blocks as study


class BlockChecks(unittest.TestCase):
    def test_samples(self):
        meta = json.loads((study.ROOT/"run.json").read_text())
        self.assertIs(meta["scored"], False)
        self.assertEqual(study.digest(Path(study.__file__)), meta["runner"])
        self.assertEqual(meta["compilers"]["copy"], meta["compilers"]["old"])
        self.assertNotEqual(meta["compilers"]["new"], meta["compilers"]["old"])
        self.assertEqual(set(meta["records"]), set(study.CASES))
        for name, row in meta["records"].items():
            self.assertEqual(sha256(study.source(name).encode()).hexdigest(), row["source"])
            self.assertEqual(set(row["images"]), {"x86_64", "aarch64", "wasm32"})
            for digest in row["images"].values():
                self.assertEqual(len(bytes.fromhex(digest)), 32)
        samples = study.ROOT/"timings.csv"
        self.assertEqual(study.digest(samples), meta["samples"])
        self.assertEqual(study.read(samples), meta["summary"])
        with samples.open(newline="") as data:
            reader = csv.reader(data)
            self.assertEqual(next(reader), study.HEADER)
            rows = list(reader)
        self.assertEqual(len(rows), 270)
        for bad in (rows[1:], rows[:-1], rows[::-1], rows+rows[:1]):
            with self.assertRaises(ValueError):
                list(study.summarize(iter(bad)))
        for field in (3, 4, 5):
            edit = rows[0].copy()
            edit[field] = "0"
            with self.assertRaises(ValueError):
                list(study.summarize(iter([edit, *rows[1:]])))

    def test_balance(self):
        for case in study.CASES:
            orders = [order for k, i, order in study.schedule() if k == case and i]
            self.assertEqual(len(set(orders)), 6)
            self.assertTrue(all(orders.count(order) == 5 for order in orders))
            self.assertEqual(study.source(case).count("[clamp(x,"), 1000)
