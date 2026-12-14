"""Exercise the controls independently of the stored file digests."""
from copy import deepcopy
import json
import unittest

from six import MODES, ORDERS, WIDE_SHAPES
from six_report import ARCHIVE, COLUMNS, analyze, validate


class RendererTests(unittest.TestCase):
    def test_trial(self):
        for shape in WIDE_SHAPES:
            reference = json.loads((ARCHIVE / (shape+".json")).read_text())
            expected = [reference[k] for k in ("sha256", "sources", "tools", "entries")]
            validate(reference, shape, *expected)
            for field, value in (("acceptance","ACCEPTED"), ("samples",0)):
                trial = deepcopy(reference)
                trial["conditions"][field] = value
                with self.subTest(shape=shape, field=field), self.assertRaises(ValueError):
                    validate(trial, shape, *expected)
            for field in ("sources", "tools", "entries", "sha256"):
                trial = deepcopy(reference)
                trial[field].popitem()
                with self.subTest(shape=shape, field=field), self.assertRaises(ValueError):
                    validate(trial, shape, *expected)
            for field in ("width", "height", "count", "passes", "verified", "order", "creation"):
                trial = deepcopy(reference)
                row = trial["engines"]["last_forward"]["webkit"]
                if field in ("order","creation"):
                    row[field].reverse()
                else:
                    row[field] += 1
                with self.subTest(shape=shape, field=field), self.assertRaises(ValueError):
                    validate(trial, shape, *expected)
            for invalid in (True, -1, float("inf"), float("nan"), None):
                trial = deepcopy(reference)
                values = trial["engines"]["first_reverse"]["node"]["samples"]["Copy relaxed"]
                if invalid is None:
                    values.pop()
                else:
                    values[0] = invalid
                with self.subTest(shape=shape, sample=invalid), self.assertRaises(ValueError):
                    validate(trial, shape, *expected)

    def test_fastest_peer_and_copy(self):
        for mode in MODES:
            rows = []
            for fastest in (1, 2, 3):
                # Slop takes two units and its copy takes the same time.
                # The hand-edited loop always loses, even when C++ wins.
                times = (2, 4, fastest, 6, 8, 7, 3, 2)
                samples = {f"{name} {mode}":[time]*11 for name,time in zip(COLUMNS,times,strict=True)}
                schedules = {key:deepcopy(samples) for key in ORDERS}
                if fastest == 1:
                    schedules["last"]["C++ "+mode] = [5]*11
                pooled = {name:[t for run in schedules.values() for t in run[name]] for name in samples}
                rows.append(("scene", "node", pooled, schedules))
            summary, variation, _, _ = analyze(mode, rows)
            self.assertEqual([row[2:] for row in summary], [["1","1","1"], ["3","0","0"], ["1","1","1"]])
            self.assertEqual(variation, [mode, "2", "1"])


if __name__ == "__main__":
    unittest.main()
