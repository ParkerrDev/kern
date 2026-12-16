"""Verify both schedules, answers, program identities and the stripe model."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import tiktoken

from evaluation.arithmetic.run import trials
from evaluation.field.run import digest
from .study import DESIGN, HERE, NAMES, TASK, sources


class Stripes(unittest.TestCase):
    def test_reports(self):
        first = json.loads((HERE / "run1.json").read_text())
        for session, pin in enumerate((
            "f48a87e2393ad3e936314ab9792d3016e8d53e5ec2669a467d0d0c551c0ab7cf",
            "abeba584dba73d76e46bccd6cb6a92d9cf401bea338188fbda8aa8173bb05ddc",
        ), 1):
            path = HERE / f"run{session}.json"
            self.assertEqual(digest(path), pin)
            data = json.loads(path.read_text())
            self.assertEqual(data["session"], session)
            for key in ("programs", "timer", "metal", "gcc", "go", "encoding", "tiktoken", "cpu", "nice"):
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
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            folder = Path(tmp)
            sources(folder, TASK)
            for name, record in programs.items():
                path = folder / name
                self.assertEqual(record["source"], digest(path))
                self.assertEqual(record["tokens"], len(enc.encode(path.read_text())))
                if name.endswith(".kn") and digest(Path("metal")) == first["metal"]:
                    exe = folder / "out"
                    subprocess.run(["./metal", "build", path, "--io", "--opt", "-o", exe],
                                   check=True, timeout=20)
                    self.assertEqual(digest(exe), record["artifact"])
        self.assertLess(programs["stripe.kn"]["tokens"], programs["stripe.c"]["tokens"])

    def test_proof(self):
        sys.path.insert(0, str(HERE.parents[2] / "tests"))
        try:
            from call_registers import replay_model
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as tmp:
            replay_model(Path(tmp), "StripeDistance", {
                "": "recurrence",
                "propext, Classical.choice, Quot.sound": "stripe",
                "propext, Quot.sound": "recover",
            })
