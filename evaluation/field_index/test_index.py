"""Replay the grouped field evidence without requiring Blood or a timing run."""
from collections import Counter
from io import StringIO
import json
import math
import unittest

from evaluation.field_index.run import (BASE, BAWK, CASES, FLAGS, GROWING, GROWING_SOURCE,
                                        HERE, OLD, ROUNDS, WARM,
                                        commands, fixture, report, rows, schedule, signature)


class GroupEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sessions = [json.loads((HERE/f"run{i}.json").read_text()) for i in (1, 2)]
        cls.compact = [json.loads((HERE/f"compact{i}.json").read_text()) for i in (1, 2)]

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
            for session in self.sessions+self.compact:
                self.assertEqual(signature(data), session["pins"][key])
                self.assertEqual(signature(oracle), session["outputs"][key])

    def test_balance(self):
        for data in self.sessions+self.compact:
            self.assertEqual((data["rounds"], data["warmup"]), (ROUNDS, WARM))
            positions = Counter()
            plan = schedule(data["seed"], compact=data["base"] == GROWING)
            for i, (trial, scheduled) in enumerate(zip(data["trials"], plan, strict=True)):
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

    def test_compact_pins(self):
        reference = self.sessions[0]["pins"]
        for i, digest in enumerate((
            "08d7e80f0f2bafe71217fb07c846b15d11e9bdb330bcea46ce10a3e8b8b9e81f",
            "97caaad24c0930bae5a56a3b532e000cfd6742cef2a8aadadf67045088221abe",
        ), 1):
            self.assertEqual(signature((HERE/f"compact{i}.json").read_bytes())[1], digest)
            data = self.compact[i-1]
            self.assertIs(data["scored"], False)
            self.assertEqual((data["base"], data["seed"], data["flags"]), (GROWING, 2612260+i, FLAGS))
            pins = data["pins"]
            self.assertEqual(pins, self.compact[0]["pins"])
            # Compiler debug paths vary by checkout. The emitted control
            # program below must match the previous measured executable.
            for key in ("timer", "meter", "blood", *CASES):
                self.assertEqual(pins[key], reference[key])
            self.assertEqual(pins["previous"], reference["source"])
            self.assertEqual(pins["previous"][1], GROWING_SOURCE)
            self.assertEqual(pins["old"], reference["metal"])
            self.assertEqual(pins["metal"][0]-pins["old"][0], 208)
            self.assertEqual(data["commands"], {k: commands(*v, compact=True) for k, v in CASES.items()})
            self.assertEqual(data["outputs"], self.sessions[0]["outputs"])

    def test_compact_report(self):
        out = StringIO()
        report(out, compact=True)
        self.assertEqual(out.getvalue(), (HERE/"compact.csv").read_text())
        results = [r for session in self.compact for r in rows(session)]
        self.assertEqual(len(results), 108)
        self.assertLess(len(results)*2*sum(math.comb(ROUNDS, k) for k in range(5))/2**ROUNDS, .00643)
        blood = [r for r in results if r[3] == "blood"]
        self.assertEqual(len(blood), 54)
        self.assertTrue(all(r[4] < r[5] and r[-1] < 1 for r in blood))
        self.assertEqual(sum(r[6] for r in blood if r[2] == "wall_ms"), 536)
        old = [r for r in results if r[3] == "old"]
        for r in old:
            key, metric = r[1:3]
            if metric == "peak_kib" and not key.endswith("-128"):
                self.assertLess(r[-1], 1)
                if key.endswith("-65536"):
                    self.assertEqual(r[5]-r[4], 1440)
                else:
                    self.assertTrue(200 <= r[5]-r[4] <= 444)
            elif key in ("count-65536", "freq-65536"):
                self.assertLess(r[-1], 1)
            else:
                self.assertTrue(r[-2] <= 1 <= r[-1])
            if key.endswith("-128") and metric == "wall_ms":
                self.assertGreater(r[4], r[5])
        text = (HERE/"compact.md").read_text()
        for key, (op, n) in CASES.items():
            cells = [op, f"{n:,}"]
            for metric in ("peak_kib", "wall_ms"):
                sample = [r for r in old if r[1:3] == (key, metric)]
                for i in (4, 5):
                    spec = ",.0f" if metric == "peak_kib" else ".2f"
                    cells.append(" / ".join(format(r[i], spec) for r in sample))
            self.assertIn("| "+" | ".join(cells)+" |", text)
