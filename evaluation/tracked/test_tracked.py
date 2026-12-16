"""Check the archived, unscored index runs without timing the tools."""
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import permutations
import json
from math import comb, isfinite
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from evaluation.tracked import run, summary


ARCHIVES = [
    (51688, "e1a2c7b3807aa27ab5c417840608846171dfff0986ccdeb048b00f3fa59c2070"),
    (77303, "a377ad6bb94610e4893d29cf00beef798304eb0e7ff0e0af7cec4be5c80d6a0f"),
    (23845, "33600db673e2e0a9b1aa6e405bbd44effdcd4d53cf4466016a7c39306690c397"),
    (25122, "8c98cf43c59feaf6d4d00cdec758d70c5aac106c5440538931daf942d3c681f3"),
]


class Tracked(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = [run.HERE/f"run{i}.json" for i in range(1, 5)]
        cls.sessions = [json.loads(path.read_bytes()) for path in cls.files]

    def test_archives(self):
        for i, (path, data, (seed, digest)) in enumerate(zip(self.files, self.sessions, ARCHIVES, strict=True)):
            self.assertEqual(run.signature(path)[1], digest)
            self.assertFalse(data["scored"])
            self.assertEqual((data["cpu"], data["nice"], data["seed"]), (26, 15, seed))
            self.assertEqual((data["rounds"], data["warmup"]), (30, 2))
            self.assertEqual(data["flags"], run.FLAGS)
            self.assertEqual(data["pins"], self.sessions[0]["pins"])
            self.assertEqual(data["pins"]["blood"][1], run.BFD)
            self.assertEqual(data["columns"], ["wall_ms", "cpu_ms", "peak_kib"])
            self.assertEqual(data["commands"], {q: run.commands(q, i >= 2) for q in ("all", "suffix")})

    def test_order(self):
        for data in self.sessions:
            seen = defaultdict(Counter)
            self.assertEqual(len(data["trials"]), 8*32)
            pairs = zip(data["trials"], run.schedule(data["seed"]), strict=True)
            for i, ((label, order, *values), ((count, version, query), expected)) in enumerate(pairs):
                self.assertEqual(label, f"{count}-v{version}-{query}")
                self.assertEqual(order, expected)
                self.assertEqual(sorted(order), sorted(run.NAMES))
                self.assertEqual(len(values), 3)
                for sample in values:
                    self.assertEqual(len(sample), 3)
                    self.assertTrue(all(isfinite(x) and x > 0 for x in sample))
                if i >= 16:
                    seen[label][tuple(order)] += 1
            self.assertEqual(len(seen), 8)
            for orders in seen.values():
                self.assertEqual(orders, {order: 5 for order in permutations(run.NAMES)})

    def test_fixtures(self):
        with TemporaryDirectory() as tmp:
            for count in (1024, 65536):
                names = run.paths(count)
                self.assertEqual(len(names), count)
                self.assertEqual(sorted(set(names)), names)
                for version in (2, 4):
                    label = f"{count}-v{version}"
                    index = run.prepare(Path(tmp)/label, count, version)
                    self.assertEqual(run.signature(index), self.sessions[0]["pins"][label])
                    for i, data in enumerate(self.sessions):
                        for query in ("all", "suffix"):
                            raw = run.output(names, query, i >= 2)
                            n = count if query == "all" else (count+4)//5
                            self.assertEqual(raw.count(b"\0"), n)
                            self.assertEqual(data["outputs"][label+"-"+query], [len(raw), sha256(raw).hexdigest()])

    def test_report(self):
        comparisons = [(i, *row) for i, data in enumerate(self.sessions, 1) for row in summary.rows(data)]
        self.assertEqual(len(comparisons), 192)
        self.assertLess(192*2*sum(comb(30, j) for j in range(5))/2**30, 0.05)
        unresolved = set()
        lower = Counter()
        for i, label, metric, peer, metal, other, wins, ratio, low, high in comparisons:
            self.assertLess(metal, other)
            self.assertLessEqual(low, ratio)
            self.assertLessEqual(ratio, high)
            self.assertLess(low, 1)
            if high >= 1:
                unresolved.add((i, label, metric, peer))
            if peer == "blood":
                lower[metric] += wins
        self.assertEqual(lower, dict(wall_ms=947, cpu_ms=960, peak_kib=960))
        self.assertEqual(unresolved, {(i, "65536-v2-suffix", metric, "git")
                                      for i in (3, 4) for metric in ("wall_ms", "cpu_ms")})
