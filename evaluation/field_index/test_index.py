"""Replay the grouped field evidence without requiring Blood or a timing run."""
from collections import Counter
from io import StringIO
import json
import math
import unittest

from evaluation.field_index.run import (BASE, BAWK, CASES, FLAGS, HERE, OLD, ROUNDS, WARM,
                                        commands, fixture, report, rows, schedule, signature)


class GroupEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sessions = [json.loads((HERE/f"run{i}.json").read_text()) for i in (1, 2)]

    def test_pins(self):
        for i, digest in enumerate((
            "a1beea81083b75024d406e372fefd4bb389f9442eb853360fcaaec7a41f54bf9",
            "dee930ea93024e50581e67883627e35f489d314a92b936600ef98b3511741b8e",
        ), 1):
            self.assertEqual(signature((HERE/f"run{i}.json").read_bytes())[1], digest)
            data = self.sessions[i-1]
            self.assertIs(data["scored"], False)
            self.assertEqual((data["base"], data["seed"], data["flags"]), (BASE, 2612160+i, FLAGS))
            self.assertEqual(data["pins"], self.sessions[0]["pins"])
            self.assertEqual(data["pins"]["previous"][1], OLD)
            self.assertEqual(data["pins"]["blood"][1], BAWK)
            self.assertEqual(data["pins"]["metal"][0]-data["pins"]["old"][0], 836)
            self.assertEqual(data["commands"], {k: commands(*case) for k, case in CASES.items()})

    def test_inputs(self):
        for key, (op, n) in CASES.items():
            data, expected = fixture(op, n)
            counts, sums = Counter(), Counter()
            for line in bytes(data).splitlines():
                fields = line.split(b"\t")
                if op == "freq":
                    counts.update(fields)
                else:
                    counts[fields[0]] += 1
                    sums[fields[0]] += int(fields[1])
            self.assertEqual((len(counts), sum(counts.values())), (n, 262144))
            if op == "mean":
                self.assertTrue(all(sums[k] % v == 0 for k, v in counts.items()))
            oracle = b"".join(k+b"\t%d\n" % (sums[k]//v if op == "mean" else v)
                              for k, v in counts.items())
            self.assertEqual(expected, oracle)
            for session in self.sessions:
                self.assertEqual(signature(data), session["pins"][key])
                self.assertEqual(signature(oracle), session["outputs"][key])

    def test_balance(self):
        for data in self.sessions:
            self.assertEqual((data["rounds"], data["warmup"]), (ROUNDS, WARM))
            positions = Counter()
            for i, (trial, scheduled) in enumerate(zip(data["trials"], schedule(data["seed"]), strict=True)):
                key, order, *samples = trial
                self.assertEqual((key, order), scheduled)
                self.assertCountEqual(order, data["commands"][key])
                for j, (name, values) in enumerate(zip(order, samples, strict=True)):
                    self.assertEqual(len(values), 3)
                    self.assertTrue(all(x > 0 and math.isfinite(x) for x in values))
                    if i >= WARM*len(CASES):
                        positions[key, name, j] += 1
            for key, tools in data["commands"].items():
                for name in tools:
                    for j in range(len(tools)):
                        self.assertEqual(positions[key, name, j], ROUNDS//len(tools))

    def test_report(self):
        out = StringIO()
        report(out)
        self.assertEqual(out.getvalue(), (HERE/"medians.csv").read_text())
        results = [r for data in self.sessions for r in rows(data)]
        self.assertEqual(len(results), 90)
        self.assertLess(len(results)*2*sum(math.comb(ROUNDS, k) for k in range(5))/2**ROUNDS, .05)
        blood = [r for r in results if r[3] == "blood"]
        self.assertEqual(len(blood), 54)
        self.assertTrue(all(r[4] < r[5] and r[-1] < 1 for r in blood))
        self.assertEqual(sum(r[6] for r in blood if r[2] == "wall_ms"), 536)
        old = [r for r in results if r[3] == "old"]
        self.assertFalse(any(r[1].endswith("-65536") for r in old))
        rss = [r for r in old if r[1].endswith("-16384") and r[2] == "peak_kib"]
        self.assertEqual(len(rss), 6)
        self.assertTrue(all(204 <= r[4]-r[5] <= 240 and r[-2] > 1 for r in rss))
        small = [r for r in old if r[1] in ("mean-128", "freq-128") and r[2] == "wall_ms"]
        self.assertEqual(len(small), 4)
        self.assertTrue(all(r[4] > r[5] and r[-2] <= 1 <= r[-1] for r in small))

    def test_readme(self):
        results = [r for session in self.sessions for r in rows(session)]
        printed = (HERE/"README.md").read_text()
        for key, (op, n) in CASES.items():
            cells = [op, f"{n:,}"]
            for tool in ("metal", "blood", "old"):
                peer = "blood" if tool == "metal" else tool
                values = [r[4 if tool == "metal" else 5] for r in results
                          if r[1:4] == (key, "wall_ms", peer)]
                cells.append(" / ".join(f"{v:.2f}" for v in values) or "over limit")
            self.assertIn("| "+" | ".join(cells)+" |", printed)
        large = [r for r in results if r[1].endswith("-65536") and r[2] == "peak_kib"]
        self.assertEqual([(min(r[i] for r in large), max(r[i] for r in large)) for i in (4, 5)],
                         [(3840, 4320), (11306, 14922)])
        shared = [r for r in results if r[1].endswith("-16384") and r[3] == "old"]
        self.assertEqual(Counter(r[2] for r in shared if r[-1] < 1), {"cpu_ms": 6, "wall_ms": 4})
        self.assertTrue(all(r[-2] <= 1 <= r[-1] for r in results
                            if r[1].endswith("-128") and r[3] == "old"))
