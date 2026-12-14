"""Check the randomized design, batch accounting and result reconstruction."""
from collections import Counter
from pathlib import Path
import platform
import shutil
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

    def test_layout(self):
        for family in copies.SHIFTS:
            plan = copies.plan(3, family=family, offset=17)
            sizes, names, flags = copies.layout(family)
            self.assertEqual(plan["offset"], 17)
            self.assertEqual(plan["family"], family)
            self.assertEqual(len(set(names)), 12)
            self.assertEqual(len(set(sizes)), 13)
            sources, targets, margin = [option.split("=")[1] for option in flags[-3:]]
            for label, s, d in zip(names, map(int, sources.split(",")),
                                   map(int, targets.split(",")), strict=True):
                self.assertLessEqual(max(s, d), int(margin))
                self.assertLess(abs(d-s), min(sizes))
                self.assertEqual(label, ("up" if d>s else "down")+str(abs(d-s)))
        for offset in (-1, 64, False):
            with self.assertRaises(ValueError):
                copies.plan(3, offset=offset)
        with self.assertRaises(ValueError):
            copies.plan(3, family="unknown")

    def test_shared_spans(self):
        if (platform.system() != "Linux" or platform.machine() != "x86_64" or
                not all(shutil.which(t) for t in ("as", "objcopy", "nm"))):
            self.skipTest("requires the native x86-64 assembler and objcopy")
        with TemporaryDirectory() as tmp:
            work = Path(tmp)
            source = work/"native/task/runtime.s"
            source.parent.mkdir(parents=True)
            expected = b"\x90"*65+b"\xc3"
            for macro, body in (("", ".fill 65,1,0x90"),
                                (".macro copy_spans\n.fill 65,1,0x90\n.endm\n", "copy_spans")):
                source.write_text(macro+"tx_copyrows:\nint3\ntx_copybytes:\n    "+body+
                                  "\n    ret\ntx_copybytes_end:\n")
                self.assertEqual(copies.extract(work, work, "helper", b"prefix"+expected), expected)
                with self.assertRaises(ValueError):
                    copies.extract(work, work, "helper", expected*2)

            source.write_text("tx_copybytes:\n    .fill 65,1,0x90\n    jmp .Labsent\ntx_copybytes_end:\n")
            with self.assertRaisesRegex(ValueError, "undefined symbol"):
                copies.extract(work, work, "helper", expected)

    def test_short_layout(self):
        sizes, names, flags = copies.layout("short")
        ns, kinds, burst = copies.layout("bursts")
        self.assertEqual((sizes, names, flags[-3:]), (ns, kinds, burst[-3:]))
        self.assertEqual(len(set(sizes)), 13)
        self.assertEqual(len(set(names)), 12)
        self.assertNotIn("-DCOPY_BURST=8", flags)
        self.assertIn("-DCOPY_BURST=8", burst)
        sources, targets, margin = [flag.split("=")[1] for flag in flags[-3:]]
        positions = set(zip(map(int, sources.split(",")), map(int, targets.split(",")), strict=True))
        for s, d in positions:
            self.assertIn((d, s), positions)
            self.assertNotEqual(s, d)
            self.assertLessEqual(max(s, d), int(margin))
        for n in sizes:
            self.assertTrue(any(abs(s-d)<n for s, d in positions))
            self.assertTrue(any(abs(s-d)>=n for s, d in positions))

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

    @patch.object(copies, "BLOCKS", 6)
    def test_shift_schedule(self):
        for family in (*copies.SHIFTS, "short", "bursts"):
            rows = []
            for b, n, k, order in copies.schedule(76, family):
                count = 4096 if family=="bursts" else (524288 if n<4096 else 4194304)//n
                rows.extend(f"{b} {n} {k} {i} {count} {(i+1)*count}" for i in order)
            cells = copies.pairs(76, rows, family)
            self.assertEqual(len(cells), 312)
            with self.assertRaises(ValueError):
                copies.pairs(76, rows, "standard")
            if family in ("short", "bursts"):
                other = "bursts" if family=="short" else "short"
                with self.assertRaises(ValueError):
                    copies.pairs(76, rows, other)

    def test_copy_bounds_match_full_sort(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("offline copy analysis requires NumPy")
        from evaluation.micro.copy_intervals import copy_bounds
        from evaluation.stats.timings import bounds
        rng = np.random.default_rng(31)
        for size, draws in ((1, 40), (7, 291), (280, 112000), (312, 112000)):
            values = rng.normal(size=draws)
            values[::7] = 0
            self.assertEqual(copy_bounds(0.25, values.copy(), size),
                             bounds(0.25, values.tolist(), size))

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
