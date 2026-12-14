"""Check previous SDK identity, timing units and disagreement across orders."""
from copy import deepcopy
import json
import unittest

from six import MODES
from six_report import COLUMNS, analyze
from suffix import ORDERS, PASSES
from suffix_report import ARCHIVE, controls, previous


class SuffixTests(unittest.TestCase):
    def test_controls(self):
        run = json.loads((ARCHIVE / "edge.json").read_text())
        hashes, entries = run["sha256"], run["entries"]
        controls(hashes, entries)
        for label in ("Prior portable", "Prior relaxed", "Hoisted relaxed", "Rust portable",
                      "Copy relaxed", "Copy portable", "Slop relaxed"):
            changed = hashes.copy()
            changed[label] = hashes["C relaxed"]
            if label == "Slop relaxed":
                changed["Copy relaxed"] = changed[label]
            with self.subTest(label=label), self.assertRaises(ValueError):
                controls(changed, entries)
        with self.assertRaises(ValueError):
            controls(hashes, {})

    def test_timing_units_and_order(self):
        for mode in MODES:
            rows = []
            for shape, prior in (("edge", 2), ("wide", 1), ("panorama", 0.5)):
                passes = PASSES[shape]
                current = "Slop "+mode
                samples = {name+" "+mode:[passes]*7 for name in COLUMNS}
                samples["Prior "+mode] = [passes*prior]*7
                schedules = {order:deepcopy(samples) for order in ORDERS}
                if shape == "edge":
                    schedules["last"][current] = [passes*3]*7
                pooled = {k:[v for r in schedules.values() for v in r[k]] for k in samples}
                rows.append((shape, "node", pooled, schedules))
            scores, times = previous(mode, rows)
            self.assertEqual(scores, [mode, "1", "1", "1", "2", "1"])
            self.assertIn("2.000000 | 1.000000 | -50.0% | 21/0/7 | no | no", times)
            self.assertIn("0.500000 | 1.000000 | +100.0% | 0/0/28 | yes | no", times)
            _, _, times, _ = analyze(mode, rows, passes=PASSES)
            self.assertIn("edge | node | 1.000000", times)
            self.assertIn("panorama | node | 1.000000", times)


if __name__ == "__main__":
    unittest.main()
