"""Check archived comparisons without running a benchmark or requiring the corpus."""
from collections import Counter
from itertools import permutations
import json
import math
import unittest

from evaluation.gzip_search.run import (BLOOD, FILES, FLAGS, HERE, ROOT, ROUNDS, TOOLS,
                                        WARMUP, commands, schedule, signature)
from evaluation.gzip_search.summary import rows


class GzipSearch(unittest.TestCase):
    def test_sessions(self):
        reference = json.loads((ROOT/"bench/cli-zstandard.json").read_text())
        pins = None
        for session, digest in enumerate([
                "8b040c28e786a1d49b95c19942d1178a6282105b6d6e257e1a0cec80a4a43f69",
                "fc35b67ad86e667ca587058499465cbfeb7a42fd6ec52c80e23fe3434010d921"], 1):
            path = HERE/f"run{session}.json"
            self.assertEqual(signature(path)[1], digest)
            data = json.loads(path.read_text())
            self.assertIs(data["scored"], False)
            self.assertEqual((data["rounds"], data["warmup"], data["seed"]), (30, 2, 12041+session))
            self.assertEqual(data["flags"], FLAGS)
            self.assertEqual(data["columns"], ["wall_ms", "cpu_ms", "peak_kib"])
            self.assertEqual(data["commands"], {key: commands(key) for key in FILES})
            if pins is None:
                pins = data["pins"]
            self.assertEqual(data["pins"], pins)
            self.assertEqual(pins["blood"][1], BLOOD["bgrep"][1])
            self.assertEqual(pins["timer"], signature(ROOT/"evaluation/distance/measure.c"))
            orders = {key: Counter() for key in FILES}
            for i, (row, plan) in enumerate(zip(data["trials"], schedule(data["seed"]), strict=True)):
                key, order, *samples = row
                self.assertEqual((key, order), plan)
                self.assertEqual(len(samples), 3)
                for sample in samples:
                    self.assertEqual(len(sample), 3)
                    self.assertTrue(all(x > 0 and math.isfinite(x) for x in sample))
                if i >= WARMUP*len(FILES):
                    orders[key][tuple(order)] += 1
            for key in FILES:
                self.assertEqual(orders[key], Counter({o: ROUNDS//6 for o in permutations(TOOLS)}))
                original = reference["inputs"][key]
                self.assertEqual(data["inputs"][key], [original["size"], original["sha256"]])
                self.assertEqual(data["outputs"][key][1], reference["fixture"][key]["sha256"])
                for i in range(FILES[key]):
                    self.assertGreater(pins[f"{key}/{i:02}.gz"][0], 0)

    def test_paired_conclusions(self):
        self.assertLess(72*2*sum(math.comb(30, k) for k in range(5))/2**30, 0.05)
        for session in (1, 2):
            results = list(rows(json.loads((HERE/f"run{session}.json").read_text())))
            self.assertEqual(len(results), 36)
            for case, metric, build, _, _, _, ratio, low, high in results:
                self.assertLessEqual(low, ratio)
                self.assertLessEqual(ratio, high)
                if metric == "peak_kib" or (build == "opt" and case in ("source", "shards")):
                    self.assertLess(high, 1)
                elif build == "opt" and case == "literals":
                    self.assertLessEqual(low, 1)
                    self.assertGreaterEqual(high, 1)
                else:
                    self.assertGreater(low, 1)
