"""Audit row accounting, fresh cases, source costs and all archived comparisons."""
from collections import Counter
import csv
from itertools import pairwise, permutations
import math
import unittest

from evaluation.centers.run import schedule
from evaluation.field.cases import GROUPS, inputs
from evaluation.field.report import serialize
from .cases import LANGS, TASKS, VARIANTS, fresh
from .report import HERE, PEERS, PRIMARY, load, outputs
from .run import PHASES, cases


class Renewal(unittest.TestCase):
    def test_inputs(self):
        self.assertEqual(len(TASKS), 48)
        self.assertEqual(Counter(TASKS.values()), Counter({g: 6 for g in GROUPS}))
        self.assertEqual(len(VARIANTS), 16)
        for t in TASKS:
            rows = dict(fresh(t))
            self.assertEqual(len(rows), 40)
            self.assertTrue(set(rows).isdisjoint(inputs(t)))
            self.assertTrue(all(s.isascii() and 0 < len(s) <= 256 and "\0" not in s for s in rows))
            singles = []
            for session in (1, 2):
                for k in range(24):
                    singles.extend(cases(t, session, "Single", k)[0])
                for phase, size in (("Batch", 256), ("Large", 4096)):
                    for k in range(-1, PHASES[phase]):
                        args, expected = cases(t, session, phase, k)
                        counts = Counter(args)
                        self.assertEqual(len(args), size)
                        self.assertEqual(set(counts), set(rows))
                        self.assertEqual(max(counts.values())-min(counts.values()), 1)
                        self.assertEqual(sum(rows[s] for s in args), expected)
            self.assertCountEqual(singles[:40], rows.keys())

    def test_balance(self):
        for session in (1, 2):
            for task in TASKS:
                for phase, count in PHASES.items():
                    for start in range(0, count, 6):
                        cycle = [schedule(session, phase, k, list(LANGS), "renewal/"+task)
                                 for k in range(start, start+6)]
                        for col in zip(*cycle, strict=True):
                            self.assertCountEqual(col, LANGS.keys())
                        self.assertCountEqual([p for row in cycle for p in pairwise(row)],
                                              permutations(LANGS, 2))

    def test_reports(self):
        for session in (1, 2):
            data = load(session)
            self.assertEqual(len(data["runs"]), 20448)
            self.assertEqual(sum(r[2] >= 0 for r in data["runs"]), 19008)
            self.assertNotIn("observer_shares_target_cpu", data["host"]["risks"])
        result = outputs()
        for name, records in result.items():
            self.assertEqual(serialize(records), (HERE / (name+".csv")).read_bytes())
        self.assertEqual(len(result["programs"]), 288)
        self.assertEqual(len(result["summary"]), len(PRIMARY)*len(PEERS))
        for row in result["summary"]:
            self.assertEqual(sum(row[k] for k in ("win", "loss", "tie", "reversal")), 48)
            self.assertAlmostEqual(row["ratio"], math.sqrt(row["session1"]*row["session2"]))
            self.assertLessEqual(row["family_p"], row["family_p_holm"])
        for row in result["pairs"]:
            if row["peer"] == "C" and row["metric"] == "o200k_base":
                self.assertLess(row["ratio"], 1, row["task"])

    def test_original_c_ceiling(self):
        with open("docs/program-costs.csv", newline="") as stream:
            limits = {r["task"]: int(r["o200k_base"]) for r in csv.DictReader(stream)
                      if r["language"] == "C"}
        self.assertEqual(limits.keys(), TASKS.keys())
        with (HERE / "programs.csv").open(newline="") as stream:
            for row in csv.DictReader(stream):
                if row["language"] == "Metal":
                    task = row["task"]
                    self.assertLess(int(row["o200k_base"]), limits[task], task)
