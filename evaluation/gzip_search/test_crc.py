"""Check matched builds, interleaving and claims for the CRC-32 follow-up."""
from collections import Counter
import json
import math
import unittest

from evaluation.gzip_search.crc import (BASE, FILES, FLAGS, HERE, NAMES, ROUNDS, WARMUP,
                                        jobs, rows, schedule, signature)


class CrcSearch(unittest.TestCase):
    def test_archives(self):
        reference = json.loads((HERE/"run1.json").read_text())
        pins = None
        for session, digest in enumerate([
                "7d8c359ef153a37a7140b291af694f57fab654bb1b8ca3fb2b2023fd8a744f4a",
                "c7a9907ba0b5b47754633f1c64bafe2d9afd58d20e3a029e60a60cf7025fb207"], 1):
            path = HERE/f"crc{session}.json"
            self.assertEqual(signature(path)[1], digest)
            data = json.loads(path.read_text())
            self.assertIs(data["scored"], False)
            self.assertEqual((data["base"], data["seed"]), (BASE, 24561+session))
            for key in ("inputs", "outputs", "columns", "rounds", "warmup", "flags"):
                self.assertEqual(data[key], reference[key])
            if pins is None:
                pins = data["pins"]
            self.assertEqual(pins, data["pins"])
            for key, value in reference["pins"].items():
                if "/" in key or key in ("blood", "timer", "meter"):
                    self.assertEqual(pins[key], value)
            self.assertEqual(pins["old-source"], reference["pins"]["source"])
            self.assertEqual(pins["old-default"], reference["pins"]["default"])
            self.assertEqual(pins["old-opt"][1], "72087f1d15368a8b8cb65b36a8d8d29c2c1a80da0749f5f705e88ff5bb114d1d")
            for build in FLAGS:
                self.assertGreater(pins[build][0], pins["old-"+build][0])
            self.assertEqual(data["commands"], {key: jobs(key) for key in FILES})
            orders = {k: [] for k in FILES}
            for i, (row, plan) in enumerate(zip(data["trials"], schedule(data["seed"]), strict=True)):
                key, order, *samples = row
                self.assertEqual((key, order), plan)
                self.assertCountEqual(order, NAMES)
                self.assertEqual(len(samples), len(NAMES))
                for sample in samples:
                    self.assertEqual(len(sample), 3)
                    self.assertTrue(all(x > 0 and math.isfinite(x) for x in sample))
                if i >= WARMUP*len(FILES):
                    orders[key].append(order)
            for group in orders.values():
                self.assertEqual(len(group), ROUNDS)
                for offset in range(0, ROUNDS, 5):
                    for column in zip(*group[offset:offset+5], strict=True):
                        self.assertEqual(Counter(column), Counter(NAMES))

    def test_intervals(self):
        self.assertLess(144*2*sum(math.comb(30, k) for k in range(5))/2**30, 0.009)
        for session in (1, 2):
            results = list(rows(json.loads((HERE/f"crc{session}.json").read_text())))
            self.assertEqual(len(results), 72)
            for case, metric, build, peer, _, _, _, ratio, low, high in results:
                self.assertLessEqual(low, ratio)
                self.assertLessEqual(ratio, high)
                uncertain = metric == "peak_kib" and peer != "blood"
                if peer == "blood" and metric == "wall_ms":
                    if build == "opt":
                        self.assertLess(ratio, 1)
                        uncertain = (session, case) in ((1, "joined"), (2, "literals"))
                    else:
                        uncertain = case in ("numbered", "joined", "literals")
                if peer == "blood" and metric == "cpu_ms" and build == "default":
                    uncertain = case == "literals"
                if uncertain:
                    self.assertLessEqual(low, 1)
                    self.assertGreaterEqual(high, 1)
                else:
                    self.assertLess(high, 1)
