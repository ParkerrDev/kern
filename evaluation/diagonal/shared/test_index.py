"""Replay all paired observations, including the slower results."""
import json
from pathlib import Path
import unittest

import tiktoken

from evaluation.arithmetic.run import trials
from evaluation.field.run import digest
from evaluation.renewal.test_count import read
from .study import DESIGN, HERE, NAMES, TASK

DIR = Path(__file__).parent


class SharedIndex(unittest.TestCase):
    def test_schedule(self):
        first = json.loads((DIR / "index1.json").read_text())
        self.assertEqual(first["metal"], read(1)["metal"])
        for session in (1, 2):
            data = json.loads((DIR / f"index{session}.json").read_text())
            self.assertEqual(data["session"], session)
            for key in ("programs", "timer", "metal", "gcc", "go", "encoding", "cpu", "nice"):
                self.assertEqual(data[key], first[key])
            self.assertEqual(data["host_observation"]["acceptance"], "NOT_RUN")
            expected = [(t, p, k, name, y) for t, p, k, name, _, y in trials(session, **DESIGN)]
            self.assertEqual(len(expected), 426)
            self.assertEqual([(*r[:4], r[-1]) for r in data["runs"]], expected)
            self.assertTrue(all(len(r) == 11 and r[4] > 0 for r in data["runs"]))
        programs = first["programs"][TASK]
        self.assertEqual(set(programs), set(NAMES))
        enc = tiktoken.get_encoding("o200k_base")
        self.assertEqual(first["encoding"], enc.name)
        for name, record in programs.items():
            path = (HERE if name.startswith("column.") else DIR) / name
            self.assertEqual(record["source"], digest(path))
            self.assertEqual(record["tokens"], len(enc.encode(path.read_text())))
        self.assertLess(programs["test.kn"]["tokens"], programs["test.c"]["tokens"])
