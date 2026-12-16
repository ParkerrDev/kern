"""Audit both compiler and source studies against the field cases."""
from pathlib import Path
import shutil
import tempfile
import unittest

import tiktoken

from evaluation.arithmetic.run import FILL_NAMES, NAMES, trials
from evaluation.field.run import digest
from .run import RUNS, TASKS, sources
from .summary import report


class Streaks(unittest.TestCase):
    def test_trials(self):
        for study, tasks in (("source", RUNS), ("reset", TASKS)):
            first = report(study, 1)
            for session in (1, 2):
                data = report(study, session)
                self.assertEqual(data["session"], session)
                self.assertEqual(data["host_observation"]["acceptance"], "NOT_RUN")
                for key in ("programs", "timer", "metal", "gcc", "go", "cpu", "nice", "encoding"):
                    self.assertEqual(data[key], first[key])
                if study == "reset":
                    self.assertEqual(first["prior"], data["prior"])
                    self.assertNotEqual(data["prior"], data["metal"])
                schedule = trials(session, fill=study == "reset", tasks=tasks, study="streaks")
                expected = [(t, p, k, name, y) for t, p, k, name, _, y in schedule]
                self.assertEqual(len(expected), 1168 if study == "reset" else 1278)
                self.assertEqual([(*r[:4], r[-1]) for r in data["runs"]], expected)
                self.assertTrue(all(len(r) == 11 and r[4] > 0 for r in data["runs"]))

    def test_sources(self):
        enc = tiktoken.get_encoding("o200k_base")
        baseline, reset = report("source", 1), report("reset", 1)
        self.assertEqual(baseline["metal"], reset["metal"])
        for task in TASKS:
            programs = reset["programs"][task]
            self.assertEqual(set(programs), set(FILL_NAMES.values()))
            self.assertEqual(programs["prior.kn"]["source"], programs["fast.kn"]["source"])
            self.assertNotEqual(programs["prior.kn"]["artifact"], programs["fast.kn"]["artifact"])
            with tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                sources(folder, task)
                shutil.copyfile(folder / "fast.kn", folder / "prior.kn")
                records = dict(programs)
                if task in RUNS:
                    forms = baseline["programs"][task]
                    self.assertEqual(set(forms), set(NAMES))
                    for name in ("fast.kn", "fast.go", "fast.c"):
                        self.assertEqual(forms[name], programs[name])
                    records.update(forms)
                    self.assertLessEqual(records["fast.kn"]["tokens"], records["base.c"]["tokens"])
                self.assertLessEqual(records["fast.kn"]["tokens"], records["fast.c"]["tokens"])
                for name, meta in records.items():
                    self.assertEqual(digest(folder / name), meta["source"])
                    self.assertEqual(len(enc.encode((folder / name).read_text())), meta["tokens"])
