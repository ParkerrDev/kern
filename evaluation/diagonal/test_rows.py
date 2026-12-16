"""Reconstruct both schedules, replies and the source comparisons."""
import json
from pathlib import Path
import tempfile
import unittest

from evaluation.arguments.run import compact
from evaluation.centers.test_centers import check_reports
from .run import HERE, NAMES, TASK, schedule


class Rows(unittest.TestCase):
    def test_reports(self):
        check_reports(self, HERE, NAMES, TASK, schedule, "held")

    def test_controls(self):
        for ext in ("c", "go"):
            source = HERE.parent / "field" / "programs" / TASK / ("main."+ext)
            self.assertEqual(source.read_bytes(), (HERE / ("table."+ext)).read_bytes())
        self.assertEqual(compact(TASK), (HERE / "table.kn").read_text())
        records = json.loads((HERE / "held1.json").read_text())["programs"]
        for name in ("table", "held"):
            self.assertLessEqual(records[name+".kn"]["tokens"], records[name+".c"]["tokens"])

    def test_proof(self):
        import sys
        sys.path.insert(0, str(HERE.parents[1] / "tests"))
        try:
            from call_registers import replay_model
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as tmp:
            replay_model(Path(tmp), "RowState", {
                "": "carried boundary",
                "propext, Classical.choice, Quot.sound": "offsets",
            })
