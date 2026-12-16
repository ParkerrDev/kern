"""Reconstruct source costs, trial order and replies for both studies."""
from pathlib import Path
import sys
import tempfile
import unittest

import tiktoken

from evaluation.arithmetic.run import NAMES, trials
from evaluation.field.run import digest
from . import local, run
from .summary import report


class Digits(unittest.TestCase):
    def test_sessions(self):
        enc = tiktoken.get_encoding("o200k_base")
        base = report("run", 1)
        for study, design, names, prepare in (("run", run.DESIGN, NAMES, run.sources),
                                               ("local", local.DESIGN, local.NAMES, local.prepare)):
            first = report(study, 1)
            self.assertEqual(first["encoding"], enc.name)
            self.assertEqual(set(first["programs"]), set(design["tasks"]))
            for session in (1, 2):
                data = report(study, session)
                self.assertEqual(data["session"], session)
                self.assertEqual(data["host_observation"]["acceptance"], "NOT_RUN")
                for key in ("timer", "metal", "gcc", "go", "cpu", "nice", "encoding"):
                    self.assertEqual(data[key], base[key])
                self.assertEqual(data["programs"], first["programs"])
                expected = [(t, p, k, n, y) for t, p, k, n, _, y in trials(session, **design)]
                self.assertEqual(len(expected), 426 * len(design["tasks"]))
                self.assertEqual([(*r[:4], r[-1]) for r in data["runs"]], expected)
                self.assertTrue(all(len(r) == 11 and r[4] > 0 for r in data["runs"]))
            for task, records in first["programs"].items():
                self.assertEqual(set(records), set(names))
                with tempfile.TemporaryDirectory() as tmp:
                    folder = Path(tmp)
                    prepare(folder, task)
                    for name, record in records.items():
                        self.assertEqual(record["source"], digest(folder / name))
                        self.assertEqual(record["tokens"], len(enc.encode((folder / name).read_text())))
                        if name.startswith("fast."):
                            self.assertEqual(record, base["programs"][task][name])
                        if name.endswith(".kn"):
                            self.assertLessEqual(record["tokens"], records[name[:-2]+"c"]["tokens"])
                            self.assertLessEqual(record["tokens"], base["programs"][task]["base.c"]["tokens"])

    def test_finite_collatz_domain(self):
        peak = longest = 0
        for start in range(1, 20001):
            x = start
            for steps in range(1000):
                peak = max(peak, x)
                if x == 1:
                    longest = max(longest, steps)
                    break
                x = x//2 if x%2 == 0 else 3*x+1
            else:
                self.fail(start)
        self.assertEqual((peak, longest), (27114424, 278))

    def test_model(self):
        sys.path.insert(0, str(run.HERE.parents[1] / "tests"))
        try:
            from call_registers import replay_model
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as work:
            replay_model(Path(work), "DigitLoops", {
                "": "initial",
                "propext": "even",
                "propext, Quot.sound": "grow odd trace",
                "propext, Classical.choice, Quot.sound": "partialWindow slide smooth seed luhn pairIndex pairs",
            })
