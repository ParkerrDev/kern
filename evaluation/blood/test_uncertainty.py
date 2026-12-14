"""Protect the complete pairing, including slower and multi-threaded sides."""
import copy
import json
import math
import statistics
import unittest

from evaluation.blood import uncertainty as study


class Uncertainty(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = study.BENCH/"blood-repeat.jsonl"
        cls.rows = list(map(json.loads, cls.source.read_bytes().splitlines()))
        cls.reference = list(map(json.loads, (study.BENCH/"blood-original.jsonl").read_bytes().splitlines()))

    def test_all_pairs(self):
        samples = study.observations(self.rows, self.reference)
        self.assertEqual(len(samples), 32)
        self.assertEqual(self.rows[0]["runs"], 40)
        results = study.report(self.source)
        expected = json.loads((study.BENCH/"blood-intervals.json").read_bytes())
        self.assertFalse(results["scored"])
        self.assertEqual(results["family_size"], 32)
        self.assertEqual(results["samples_sha256"], expected["samples_sha256"])
        self.assertEqual(results["reference_sha256"], expected["reference_sha256"])
        self.assertEqual(set(results["cells"]), set(expected["cells"]))
        document = (study.published.ROOT/"docs/blood.md").read_text()
        for case in study.CASES:
            fields = []
            for peer in study.PEERS:
                cell = results["cells"][f"{case} / {peer}"]
                low, high = cell["simultaneous95"]
                fields.append(f"{cell['ratio']:.3f} [{low:.3f}, {high:.3f}]")
            self.assertIn("| "+case+" | "+" | ".join(fields)+" |", document)
        for key, cell in results["cells"].items():
            ratio = statistics.geometric_mean(x["candidate"]/x["baseline"] for x in samples[key])
            self.assertTrue(math.isclose(cell["ratio"], ratio))
            self.assertAlmostEqual(cell["ratio"], expected["cells"][key]["ratio"])
            for bound in ("pointwise95", "simultaneous95"):
                for x,y in zip(cell[bound], expected["cells"][key][bound], strict=True):
                    self.assertAlmostEqual(x, y)

    def test_loop_lowering_run(self):
        path = study.BENCH/"blood-loops.jsonl"
        expected = json.loads((study.BENCH/"blood-loops-intervals.json").read_bytes())
        self.assertEqual(study.report(path), expected)
        self.assertEqual(expected["family_size"], 32)
        for cell in expected["cells"].values():
            self.assertEqual(cell["candidate"]["n"], 30)
            self.assertEqual(cell["baseline"]["n"], 30)

    def test_extended_register_run(self):
        report = study.report(study.BENCH/"blood-scalars.jsonl")
        self.assertEqual(report, json.loads((study.BENCH/"blood-scalars-intervals.json").read_bytes()))
        self.assertFalse(report["scored"])
        self.assertEqual(report["family_size"], 32)
        table = []
        for case in study.CASES:
            row = [case]
            for peer in study.PEERS:
                cell = report["cells"][f"{case} / {peer}"]
                self.assertEqual((cell["candidate"]["n"], cell["baseline"]["n"]), (30, 30))
                low, high = cell["simultaneous95"]
                row.append(f"{cell['ratio']:.3f} [{low:.3f}, {high:.3f}]")
            table.append("| " + " | ".join(row) + " |")
        doc = (study.BENCH.parent/"docs/blood.md").read_text()
        section = doc.split("## Extended loop registers\n", 1)[1].split("\n## ", 1)[0]
        self.assertEqual([line for line in section.splitlines() if line.startswith("| ")][2:], table)

    def test_reject_changed_samples(self):
        for key, value in (("exit", 1), ("normalized", ["a"*64, 0]), ("block", 1),
                           ("position", -1), ("wall_ns", 0), ("stdout_sha256", "")):
            row = copy.deepcopy(self.rows[1])
            row["sides"]["rust"]["samples"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                study.validated(self.rows[0], row, self.reference[1])
        with self.assertRaises(ValueError):
            study.observations(self.rows[:-1], self.reference)
        bad = copy.deepcopy(self.rows[1])
        bad["sides"]["blood -j1"]["samples"].pop()
        with self.assertRaises(ValueError):
            study.validated(self.rows[0], bad, self.reference[1])
