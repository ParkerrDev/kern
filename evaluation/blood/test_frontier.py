"""Replay the two walker studies, including all warmups and negative controls."""
import json
import unittest

from evaluation.blood import frontier as f


class WalkerPairs(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(f.REPORT.read_bytes())

    def test_estimates_and_table(self):
        estimates = f.analyze(self.data)
        self.assertEqual(estimates, self.data["estimates"])
        cells = estimates["cells"]
        self.assertEqual(len(cells), 12)
        guide = (f.p.ROOT/"docs/blood.md").read_text()
        section = guide.split("## Comparing the two walkers\n")[1].split("\n## ")[0]
        expected = []
        for tree in f.TREES:
            row = [tree.title()]
            for metric in ("wall_ms", "cpu_ms"):
                cell = cells[f"{tree} / {metric}"]
                row += [f"{cell[key]['median']:.2f}" for key in ("baseline", "candidate")]
                lo, hi = cell["simultaneous95"]
                row.append(f"{cell['ratio']:.3f} [{lo:.3f}, {hi:.3f}]")
            expected.append("| " + " | ".join(row) + " |")
        self.assertEqual([line for line in section.splitlines() if line.startswith("| ")][2:], expected)

    def test_earlier_build(self):
        old = json.loads(f.REPORT.with_name("traversal-frontier-initial.json").read_bytes())
        self.assertEqual(f.analyze(old, initial=True), old["estimates"])
        with self.assertRaisesRegex(ValueError, "changed study"):
            f.analyze(old)

    def test_binding(self):
        plan = self.data["plan"]
        for change in ({"scored":True}, {"blocks":20}, {"seed":1}, {"flags":[]}, {"images":{}}):
            with self.assertRaisesRegex(ValueError, "changed study"):
                f.analyze(self.data | {"plan":plan | change})

    def test_schedule(self):
        runs = self.data["runs"]
        for changed in (runs[1:], runs[1:2]+runs, runs + [runs[-1]]):
            with self.assertRaises(ValueError):
                f.analyze(self.data | {"runs":changed})
        runs[0]["trials"] = dict(reversed(runs[0]["trials"].items()))
        with self.assertRaisesRegex(ValueError, "different schedule"):
            f.analyze(self.data)

    def test_output_and_timing(self):
        for i in (0, 18):
            for trial in self.data["runs"][i]["trials"].values():
                for key, bad in (("output", ["0"*64, 0]), ("exit", 1), ("exit", False),
                                 ("wall_ns", 0), ("cpu_us", -1)):
                    original = trial[key]
                    trial[key] = bad
                    with self.assertRaises(ValueError):
                        f.analyze(self.data)
                    trial[key] = original
