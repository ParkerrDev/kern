"""Check the randomized design, batch accounting and result reconstruction."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from evaluation.micro import copy_batch as copies


class Copies(TestCase):
    def test_control(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            program = path/"process/Kern/program"
            program.parent.mkdir(parents=True)
            program.write_bytes(b"header-body")
            (path/"current_copy.bin").write_bytes(b"body")
            with self.assertRaises(ValueError):
                copies.retained(path/"reject", path)
            pins = {"old": (copies.digest(b"header-body"), copies.digest(b"body")),
                    "other": (copies.digest(b"header-tail"), copies.digest(b"tail"))}
            with patch.dict(copies.CONTROLS, pins, clear=True):
                self.assertEqual(copies.retained(path/"good", path), ("old", b"body"))
                self.assertEqual(copies.retained_name(b"header-tail", b"tail"), "other")
                self.assertEqual((path/"good/previous_copy.bin").read_bytes(), b"body")
                (path/"current_copy.bin").write_bytes(b"tail")
                with self.assertRaises(ValueError):
                    copies.retained(path/"reject", path)
            with patch.dict(copies.CONTROLS, {"dup": (copies.digest(b"aa"), copies.digest(b"a"))}):
                with self.assertRaises(ValueError):
                    copies.retained_name(b"aa", b"a")
        with self.assertRaises(ValueError):
            copies.plan(3, "unknown")

    def test_orders(self):
        counts = {}
        for b, n, k, order in copies.schedule(8812):
            key = n, k, b<copies.WARMUPS
            counts.setdefault(key, Counter())[order] += 1
        self.assertEqual(len(counts), 2*len(copies.SIZES)*len(copies.KINDS))
        for (_, _, warmup), totals in counts.items():
            self.assertEqual(len(totals), 6)
            self.assertEqual(set(totals.values()), {1 if warmup else 10})

    @patch.object(copies, "SIZES", (169, 4096))
    @patch.object(copies, "BLOCKS", 6)
    def test_pairs(self):
        rows = []
        for b, n, k, order in copies.schedule(76):
            count = (524288 if n<4096 else 4194304)//n
            rows.extend(f"{b} {n} {k} {i} {count} {(i+1)*count}" for i in order)
        cells = copies.pairs(76, rows)
        self.assertEqual(len(cells), 16)
        for key, pairs in cells.items():
            self.assertEqual([r["block"] for r in pairs], list("012345"))
            self.assertEqual({r["candidate"] for r in pairs}, {1})
            self.assertEqual({r["baseline"] for r in pairs}, {3 if key.endswith("libc") else 2})
        for bad in (rows[1:], rows[:-1], rows+rows[:1], rows[1::-1]+rows[2:]):
            with self.assertRaises(ValueError):
                copies.pairs(76, bad)
        for field in range(6):
            row = rows[-1].split()
            row[field] = "-1"
            with self.assertRaises(ValueError):
                copies.pairs(76, rows[:-1]+[" ".join(row)])

    def test_interval_arithmetic(self):
        try:
            import numpy
        except ImportError:
            self.skipTest("offline copy analysis requires NumPy")
        from evaluation.micro import copy_intervals as intervals
        rows = [dict(block=str(i), first="candidate" if i%2 else "baseline", candidate=5,
                     baseline=10, candidate_ok=True, baseline_ok=True) for i in range(copies.BLOCKS)]
        with patch.object(intervals, "DRAWS", 800):
            result = intervals.estimates({"a":rows}, ["a"])
            self.assertEqual(result["numpy"], numpy.__version__)
            lower, upper = result["cells"]["a"]["simultaneous95"]
            self.assertAlmostEqual(lower, 0.5)
            self.assertAlmostEqual(upper, 0.5)
            with self.assertRaises(ValueError):
                intervals.estimates({"a":rows[::-1]}, ["a"])
            with self.assertRaises(ValueError):
                intervals.estimates({"a":rows}, ["a", "a"])
        with patch.object(intervals, "DRAWS", 39):
            with self.assertRaises(ValueError):
                intervals.estimates({"a":rows}, ["a"])
