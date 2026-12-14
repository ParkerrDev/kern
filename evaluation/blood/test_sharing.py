"""Check the work sharing comparison and the rejected utility run offline."""
import copy
import json
import unittest

from evaluation.blood import sharing as f, workers as w


class WorkSharing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads(f.REPORT.read_bytes())

    def test_published_results(self):
        estimates = f.analyze(self.record)
        self.assertEqual(estimates, self.record["estimates"])
        self.assertEqual(len(estimates["cells"]), 12)
        self.assertEqual(len(self.record["runs"]), 198)
        guide = (f.p.ROOT/"docs/blood.md").read_text()
        section = guide.split("## Comparing work sharing\n")[1].split("\n## ")[0]
        expected = []
        for tree in f.frontier.TREES:
            row = [tree.title()]
            for metric in ("wall_ms", "cpu_ms"):
                cell = estimates["cells"][f"{tree} / {metric}"]
                row += [f"{cell[key]['median']:.2f}" for key in ("baseline", "candidate")]
                lo, hi = cell["simultaneous95"]
                row.append(f"{cell['ratio']:.3f} [{lo:.3f}, {hi:.3f}]")
            expected.append("| " + " | ".join(row) + " |")
        self.assertEqual([s for s in section.splitlines() if s.startswith("| ")][2:], expected)

    def test_plan(self):
        plan = self.record["plan"]
        for field in ("compiler", "inventory", "runner", "validator", "launcher", "recipes", "flags",
                      "scored", "warmup", "blocks", "seed", "arguments"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "changed comparison"):
                f.analyze(self.record | {"plan": plan | {field: None}})
        for key in f.SOURCES:
            changed = copy.deepcopy(plan)
            changed["images"][key]["binary"] = "0"*64
            with self.assertRaisesRegex(ValueError, "changed comparison"):
                f.analyze(self.record | {"plan": changed})

    def test_schedule(self):
        runs = self.record["runs"]
        reversed_first = runs[0] | {"trials": dict(reversed(runs[0]["trials"].items()))}
        for bad in (runs[:-1], [reversed_first]+runs[1:], runs[1:], runs+[runs[-1]]):
            with self.assertRaises(ValueError):
                f.analyze(self.record | {"runs": bad})

    def test_results(self):
        runs = copy.deepcopy(self.record["runs"])
        for i in (0, 18):
            for trial in runs[i]["trials"].values():
                for field, bad in (("exit", False), ("exit", 1), ("wall_ns", 0), ("cpu_us", -1),
                                   ("output", ["0"*64, trial["output"][1]])):
                    previous = trial[field]
                    trial[field] = bad
                    with self.subTest(index=i, field=field), self.assertRaises(ValueError):
                        f.analyze(self.record | {"runs": runs})
                    trial[field] = previous

    def test_missed_memory_sample(self):
        missed = w.BENCH/"blood-pool-missed.jsonl"
        rows = list(map(json.loads, missed.read_bytes().splitlines()))
        self.assertEqual(rows[0], json.loads(w.POOL.read_bytes().splitlines()[0]))
        gaps = [(key, name, i) for key, row in zip(w.KEYS, rows[1:-1], strict=True)
                for name, side in row["sides"].items()
                for i, sample in enumerate(side["tree_memory"]) if not sample["samples"]]
        self.assertEqual(gaps, [("files", "kern", 4)])
        with self.assertRaisesRegex(ValueError, "invalid measurement"):
            w.observations(rows, ordered=True, revision="pool")

    def test_interrupted_comparison(self):
        path = w.BENCH/"blood-pool-interrupted.jsonl"
        rows = list(map(json.loads, path.read_bytes().splitlines()))
        self.assertEqual(rows[0], json.loads(w.POOL.read_bytes().splitlines()[0]))
        self.assertEqual(len(rows), 6)
        with self.assertRaisesRegex(ValueError, "incomplete ordered comparison"):
            w.observations(rows, ordered=True, revision="pool")
