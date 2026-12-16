"""Reconstruct compiled sources, paired schedules, replies and proof inventory."""
from pathlib import Path
import sys
import tempfile
import unittest

from evaluation.centers.test_centers import check_reports
from .run import HERE, STUDIES, names, schedule, sources
from .summary import records


class Slices(unittest.TestCase):
    def test_sessions(self):
        for study, (task, form) in STUDIES.items():
            with self.subTest(study=study), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                sources(task, form, folder)
                for session in (1, 2):
                    name = f"{study}-{session}.json"
                    (folder / name).symlink_to((HERE / name).resolve())
                check_reports(self, folder, names(form), task, schedule(task, form), study+"-")
                programs = records(study, 1)["programs"]
                for label in ("scan", form):
                    self.assertLessEqual(programs[label+".kn"]["tokens"], programs[label+".c"]["tokens"])
                if form == "slice":
                    self.assertLessEqual(programs["slice.kn"]["tokens"], programs["scan.c"]["tokens"])
                else:
                    for ext in ("kn", "c", "go"):
                        name = "scan."+ext
                        self.assertEqual(programs[name], records(task, 1)["programs"][name])

    def test_lean(self):
        sys.path.insert(0, str(HERE.parents[1] / "tests"))
        try:
            from call_registers import replay_model
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as tmp:
            replay_model(Path(tmp), "SliceSearch", {
                "propext, Quot.sound": "invariant longest",
                "propext, Classical.choice, Quot.sound": "skip earlierPair",
            })
