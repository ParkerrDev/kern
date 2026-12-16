"""Check proofs, source costs, balanced blocks and exact answers."""
from itertools import pairwise, permutations
from pathlib import Path
import sys
import tempfile
import unittest

import tiktoken

from evaluation.centers.run import schedule
from evaluation.field.run import digest
from .run import HERE, NAMES, PHASES, TASKS, sources, trials
from .summary import report


class Arithmetic(unittest.TestCase):
    def test_proof(self):
        sys.path.insert(0, str(HERE.parents[1] / "tests"))
        try:
            from call_registers import replay_model
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as tmp:
            replay_model(Path(tmp), "PrefixCoins", {
                "propext, Quot.sound": "minimum attainable step advance",
                "propext, Classical.choice, Quot.sound": "interval",
            })

    def test_schedule(self):
        for session in (1, 2):
            for task in TASKS:
                for phase, count in PHASES.items():
                    for start in range(0, count, 6):
                        cycle = [schedule(session, phase, k, NAMES, "arithmetic/"+task)
                                 for k in range(start, start+6)]
                        for pos in zip(*cycle, strict=True):
                            self.assertCountEqual(pos, NAMES)
                        self.assertCountEqual([p for row in cycle for p in pairwise(row)],
                                              permutations(NAMES, 2))

    def test_programs(self):
        first, second = report(1), report(2)
        enc = tiktoken.get_encoding("o200k_base")
        for key in ("programs", "timer", "metal", "gcc", "go", "cpu", "nice", "encoding"):
            self.assertEqual(first[key], second[key])
        self.assertEqual(first["encoding"], enc.name)
        self.assertEqual(set(first["programs"]), set(TASKS))
        for task, builds in first["programs"].items():
            with tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                sources(folder, task)
                self.assertEqual(set(builds), set(NAMES))
                for name, record in builds.items():
                    src = folder/name
                    self.assertEqual(record["source"], digest(src))
                    self.assertEqual(record["tokens"], len(enc.encode(src.read_text())))
                    self.assertGreater(record["bytes"], 0)
                    self.assertRegex(record["artifact"], "^[0-9a-f]{64}$")
                for form in ("base", "fast"):
                    self.assertLessEqual(builds[form+".kn"]["tokens"], builds[form+".c"]["tokens"])
                    self.assertLessEqual(builds[form+".kn"]["tokens"], builds["base.c"]["tokens"])

    def test_rows(self):
        for session in (1, 2):
            data = report(session)
            self.assertEqual(data["session"], session)
            self.assertEqual(data["host_observation"]["acceptance"], "NOT_RUN")
            expected = [(t, ph, k, name, y) for t, ph, k, name, _, y in trials(session)]
            self.assertEqual(len(expected), 852)
            self.assertEqual([(*r[:4], r[-1]) for r in data["runs"]], expected)
            self.assertTrue(all(len(r) == 11 and r[4] > 0 for r in data["runs"]))
