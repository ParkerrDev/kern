"""Check both published schedules and regenerate the unsigned-word fixtures."""
import hashlib
import json
import math
import unittest

from .programs import CASES, inputs, metal
from .summary import HERE, NAMES


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Records(unittest.TestCase):
    def test_reports(self):
        identities = {}
        for reverse, filename in enumerate(("selection.json", "selection-repeat.json")):
            report = json.loads((HERE / filename).read_text())
            self.assertEqual(report["reverse"], bool(reverse))
            self.assertEqual(report["host_observation"]["acceptance"], "NOT_RUN")
            self.assertEqual(set(report["programs"]), {c.name for c in CASES})
            for case in CASES:
                task = report["programs"][case.name]
                data, answer = inputs(case, 16, 9229 + reverse)
                self.assertEqual((task["input"], task["output"]), (sha(data), sha(answer)))
                programs = task["programs"]
                self.assertEqual(set(programs), set(NAMES))
                for name, program in programs.items():
                    if name in ("prior", "metal"):
                        self.assertEqual(program["source"], sha(metal(case).encode()))
                    for field in ("tokens", "instructions", "bytes"):
                        self.assertGreater(program[field], 0)
                    key = (case.name, name)
                    identity = tuple(program[k] for k in ("source", "tokens", "artifact", "bytes"))
                    self.assertEqual(identities.setdefault(key, identity), identity)
                expected = [(mode, i, NAMES[(j + (3-i if reverse else i)) % 4])
                            for mode, n in (("build", 4), ("empty", 12), ("full", 12))
                            for i in range(n) for j in (0, 1, 3, 2)]
                self.assertEqual([tuple(row[:3]) for row in task["runs"]], expected)
                for _, _, _, wall, cpu, rss in task["runs"]:
                    self.assertTrue(math.isfinite(wall) and wall > 0 and 0 <= cpu < math.inf and rss >= 0)
