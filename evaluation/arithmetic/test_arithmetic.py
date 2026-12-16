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

    def test_fill(self):
        from .run import FILL_NAMES, FILL_PHASES
        first = report(1, "fill")
        for session in (1, 2):
            original = report(session)
            data = report(session, "fill")
            self.assertEqual(data["session"], session)
            self.assertEqual(data["host_observation"]["acceptance"], "NOT_RUN")
            self.assertEqual(data["prior"], original["metal"])
            self.assertNotEqual(data["prior"], data["metal"])
            for key in ("metal", "programs", "timer", "cpu", "nice", "go", "gcc", "encoding"):
                self.assertEqual(data[key], first[key])
            expected = [(t, ph, k, name, y) for t, ph, k, name, _, y in trials(session, fill=True)]
            self.assertEqual(len(expected), 584)
            self.assertEqual([(*r[:4], r[-1]) for r in data["runs"]], expected)
            self.assertTrue(all(len(r) == 11 and r[4] > 0 for r in data["runs"]))
            for task in TASKS:
                builds = data["programs"][task]
                self.assertCountEqual(builds, FILL_NAMES.values())
                for name in ("fast.c", "fast.go", "prior.kn"):
                    old = "fast.kn" if name == "prior.kn" else name
                    self.assertEqual(builds[name], original["programs"][task][old])
                for key in ("source", "tokens"):
                    self.assertEqual(builds["prior.kn"][key], builds["fast.kn"][key])
                if task == "coins":
                    self.assertEqual(builds["prior.kn"], builds["fast.kn"])
                else:
                    self.assertEqual(builds["prior.kn"]["bytes"] - builds["fast.kn"]["bytes"], 22)
                for phase, count in FILL_PHASES.items():
                    names = [label for t, ph, k, label, _ in expected
                             if (t, ph) == (task, phase) and k >= 0]
                    for start in range(0, count*4, 16):
                        cycle = [names[i:i+4] for i in range(start, start+16, 4)]
                        for pos in zip(*cycle, strict=True):
                            self.assertCountEqual(pos, builds)
                        self.assertCountEqual([p for row in cycle for p in pairwise(row)],
                                              permutations(builds, 2))
