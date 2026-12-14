"""Regression checks for the public, unscored Blood review plan."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from evaluation.blood import matrix as m
from evaluation.contract import MANIFEST_SHA, canonical, catalog


class Matrix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = catalog()
        cls.p = m.plan()
        cls.axes = cls.p["axes"]
        cls.report = m.summary()

    def test_identity_and_contract(self):
        self.assertEqual(self.p["contract"]["manifest_sha256"], MANIFEST_SHA)
        self.assertEqual(self.p["blood"]["repository"], "https://github.com/anomalyco/blood")
        self.assertEqual(self.p["blood"]["revision"], "16bcbeefbb553d971d6462f554e00de412a9af95")
        self.assertEqual(self.p["blood"]["catalog"], self.original["comparators"]["Blood"])
        self.assertIsNone(self.p["blood"]["compiler_sha256"])
        self.assertIsNone(self.p["blood"]["compiler_version"])
        self.assertEqual(self.axes["targets"], self.original["targets"])
        self.assertEqual(set(self.axes["blood_review"]), set(self.original["targets"]))
        self.assertEqual(self.p["counts"]["milestones"], {"M1": 18, "STRETCH": 11})
        self.assertEqual(self.axes["targets"]["X-SLOP100"]["selector"]["baseline"], "Rust")
        for entry in self.axes["blood_review"].values():
            self.assertEqual(entry["status"], "BLOCKED")
            self.assertEqual(entry["tracks"], ["idiomatic", "equal_assurance"])
            self.assertTrue(entry["suites"])
        self.assertEqual(self.p["policy"]["statistics"]["bootstrap_resamples"], 10000)
        self.assertIsNone(self.p["policy"]["statistics"]["family_digest"])
        self.assertEqual(json.loads(canonical(self.p)), self.p)

    def test_template_product(self):
        coverage = Counter()
        for group in self.axes["template_groups"]:
            for key in group["templates"]:
                row = self.original["cases"][key]
                coverage[key] += 1
                self.assertEqual(group["scope"], row["scope"])
                self.assertEqual(group["core"], row["core_performance_case"])
                self.assertEqual(group["suite"], row["suite_id"])
                self.assertEqual(self.axes["suites"][row["suite_id"]],
                                 self.original["suites"][row["suite_id"]]["metric_categories"])
                self.assertEqual(set(group["selectors"]), {tid for tid, t in self.axes["targets"].items()
                                                         if key in t.get("selector", {}).get("case_ids", [])})
                if row["suite_id"] == "BS-GPU":
                    self.assertEqual(group["hardware_links"], ["H3"])
                if row["suite_id"] == "BS-ASM":
                    self.assertEqual(group["hardware_links"], [m.ISA[row["parameters"]["target"]]])
        self.assertEqual(coverage, Counter(self.original["cases"].keys()))
        n = self.report["counts"]
        self.assertEqual(n["scopes"], {"M1": 532, "M1_MEASURE_ONLY": 19, "RESEARCH": 2})
        self.assertEqual(n["core_templates"], 47)
        self.assertEqual(n["review_coordinates"], 553 * 264 * 2 * 3)
        self.assertEqual(n["optimization_role_coordinates"], 553 * 156 * 2 * 3)
        self.assertEqual(n["directional_optimization_coordinates"], 553 * 155 * 2 * 3)

    def test_objectives_and_denominators(self):
        self.assertEqual(self.report["direction_unresolved"], ["MET-AGN-021"])
        self.assertEqual(self.report["counts"]["optimization_directions"],
                         {"minimize": 149, "maximize": 6, "observe": 1})
        self.assertEqual(self.axes["metrics"].keys(), self.original["metrics"].keys())
        for key, entry in self.axes["metrics"].items():
            source = self.original["metrics"][key]
            for field in ("role", "direction", "unit", "category"):
                self.assertEqual(source[field], entry[field])
            if source["role"].startswith("optimize_"):
                self.assertEqual(entry["rule"], {"minimize": "upper95_strictly_below_parity",
                                                 "maximize": "lower95_strictly_above_parity",
                                                 "observe": "direction_unresolved"}[entry["direction"]])
            else:
                self.assertIn(entry["rule"], {"diagnostic_only", "gate_or_coverage_only"})
        for key in ("MET-MEM-011", "MET-FLT-022"):
            self.assertEqual(self.axes["metrics"][key]["denominator"], "derived_from_trace")
        for key in ("MET-COR-004", "MET-BLD-048"):
            self.assertEqual(self.axes["metrics"][key]["denominator"], "positive_underlying_denominator")

    def test_selector_outside_category_and_no_exclusion(self):
        for template in self.axes["targets"]["M1-START"]["selector"]["case_ids"]:
            for track in self.axes["tracks"]:
                record = m.cell(template, "MET-RUN-006", track, "H1")
                self.assertEqual(record["metric_links"], ["M1-START"])
                arm = m.cell(template, "MET-RUN-006", track, "H2")
                self.assertNotIn("M1-START", arm["metric_links"])
        unresolved = m.cell("BS-PROOF-0001", "MET-GPU-001", "equal_assurance", "H3")
        self.assertEqual(unresolved["metric_links"], [])
        self.assertIsNone(unresolved["applicable"])
        self.assertIsNone(unresolved["comparable"])

    def notice(self, **alt):
        row = dict(template="BS-GREP-0001", metric="MET-RUN-001", hardware="H1", track="idiomatic",
                   issue="unavailable", reason="unit test notice", evidence_sha256="4" * 64,
                   plan_sha256=self.report["plan_sha256"], blood_revision=m.REVISION)
        row.update(alt)
        return row

    def test_missing_blocked_and_incorrect(self):
        records = [self.notice(issue=x) for x in m.GAPS]
        records.append(self.notice(issue="mismatched", hardware="H2"))
        records.append(self.notice(issue="unsupported", metric="MET-AGN-021"))
        projected = m.project(records)
        self.assertEqual(projected["review"]["coordinates_without_notices"], 875952 - 3)
        self.assertEqual(projected["review"]["directional_without_notices"], 514290 - 2)
        self.assertEqual(projected["review"]["notices"], len(records))
        self.assertEqual(projected["review"]["authorized_exclusions"], 0)
        for report in (self.report, projected):
            self.assertEqual(report["status"], "BLOCKED")
            self.assertFalse(report["scored"] or report["frozen"])
            self.assertFalse(report["acceptance"]["dominance_established"])
            self.assertEqual(report["acceptance"]["verified_pairs"], 0)
            for field in ("applicable", "comparable", "strict_wins", "fraction_won", "simultaneous_bounds"):
                self.assertIsNone(report["acceptance"][field])

    def test_invalid_notice_rejected(self):
        for change in [dict(metric="MET-GPU-999"), dict(track="default"), dict(hardware="H4"),
                       dict(template="BS-PROOF-0000"), dict(evidence_sha256=None), dict(issue="PASS"),
                       dict(issue="NOT_APPLICABLE"), dict(reason="  "), dict(scored=True), dict(wins=1),
                       dict(blood_revision="0"*40), dict(plan_sha256="0"*64), dict(score=0.98)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                m.project([self.notice(**change)])
        with self.assertRaises(ValueError):
            m.project([self.notice(), self.notice()])
        with self.assertRaises(ValueError):
            json.loads('{"issue":"unavailable","issue":"unreviewed"}', object_pairs_hook=m.unique_fields)

    def test_plan_replay(self):
        cmd = [sys.executable, "-B", "-m", "evaluation.blood.matrix"]
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "plan.json"
            raw = subprocess.check_output([*cmd, "plan"])
            self.assertEqual(sha256(raw).hexdigest(), self.report["plan_sha256"])
            path.write_bytes(raw)
            self.assertEqual(json.loads(subprocess.check_output([*cmd, "check", path])), self.report)
            changed = json.loads(raw)
            changed["axes"]["targets"].pop("X-DOMINANCE")
            path.write_bytes(canonical(changed) + b"\n")
            self.assertNotEqual(subprocess.run([*cmd, "check", path], capture_output=True).returncode, 0)


if __name__ == "__main__":
    unittest.main()
