"""Check the five-phase stamp comparison and replay its invariants."""
from itertools import pairwise
import json
from pathlib import Path
import sys
import tempfile
import unittest

import tiktoken

from evaluation.arithmetic.run import trials
from evaluation.field.run import digest
from .stamp import DESIGN, HERE, NAMES, TASK
from .stamp_check import cases, coverage


class Stamps(unittest.TestCase):
    def test_cases(self):
        self.assertEqual(len(cases()), 4965)
        self.assertEqual(len({k for s in coverage() for k in pairwise(s)}), 255**2)

    def test_reports(self):
        enc = tiktoken.get_encoding("o200k_base")
        first = json.loads((HERE / "stamp1.json").read_text())
        for session in (1, 2):
            data = json.loads((HERE / f"stamp{session}.json").read_text())
            self.assertEqual(data["session"], session)
            for field in ("programs", "metal", "go", "gcc", "encoding", "timer", "cpu", "nice"):
                self.assertEqual(data[field], first[field])
            self.assertEqual(data["host_observation"]["acceptance"], "NOT_RUN")
            expected = [(t, p, k, name, y) for t, p, k, name, _, y in trials(session, **DESIGN)]
            self.assertEqual(len(expected), 426)
            self.assertEqual([(*r[:4], r[-1]) for r in data["runs"]], expected)
            self.assertTrue(all(len(r) == 11 and r[4] > 0 for r in data["runs"]))
        self.assertEqual(first["encoding"], enc.name)
        programs = first["programs"][TASK]
        self.assertEqual(set(programs), set(NAMES))
        for name, record in programs.items():
            src = HERE / TASK / name
            self.assertEqual(record["source"], digest(src))
            self.assertEqual(record["tokens"], len(enc.encode(src.read_text())))
        for peer in ("stamp.c", "slice.c"):
            self.assertLessEqual(programs["stamp.kn"]["tokens"], programs[peer]["tokens"])

    def test_proof(self):
        sys.path.insert(0, str(HERE.parents[1] / "tests"))
        try:
            from call_registers import replay_model
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as tmp:
            replay_model(Path(tmp), "PairStamp", {
                "propext": "start",
                "propext, Quot.sound": "record distinct",
                "propext, Classical.choice, Quot.sound": "packed restart",
            })
