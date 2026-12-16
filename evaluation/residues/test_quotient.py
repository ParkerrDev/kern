"""Reconstruct all four source sets and every paired compiler observation."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import tiktoken

from evaluation.arithmetic.run import FILL_NAMES, trials
from evaluation.field.run import digest
from .quotient import HERE, TASKS, prepare
from .summary import read


class Quotient(unittest.TestCase):
    def test_sessions(self):
        first = read(1, "paired")
        for session, pin in enumerate((
            "889bd7a1133044ef738f9475f8bfd744f5570dc9a66dbd16154f4c0bd7c51d45",
            "92f6332916ab568f3117165fa9fe189485240345091455ebdb3b451902ef6c05",
        ), 1):
            self.assertEqual(digest(HERE / f"paired{session}.json"), pin)
            data = read(session, "paired")
            self.assertEqual(data["session"], session)
            self.assertEqual(data["host_observation"]["acceptance"], "NOT_RUN")
            for key in ("prior", "metal", "gcc", "go", "timer", "cpu", "nice",
                        "programs", "tiktoken", "encoding", "columns"):
                self.assertEqual(data[key], first[key])
            expected = [(t, phase, k, name, y) for t, phase, k, name, _, y
                        in trials(session, fill=True, tasks=TASKS)]
            self.assertEqual(len(expected), 1168)
            self.assertEqual([(*r[:4], r[-1]) for r in data["runs"]], expected)
            self.assertTrue(all(len(r) == 11 and r[4] > 0 for r in data["runs"]))

    def test_programs(self):
        data = read(1, "paired")
        self.assertEqual(data["prior"], read(1)["versions"]["Metal"])
        self.assertEqual(data["encoding"], "o200k_base")
        enc = tiktoken.get_encoding(data["encoding"])
        self.assertEqual(set(data["programs"]), set(TASKS))
        for task in TASKS:
            with self.subTest(task=task), tempfile.TemporaryDirectory(dir="build") as tmp:
                folder = Path(tmp)
                prepare(folder, task)
                src = folder / "fast.kn"
                shutil.copyfile(src, folder / "prior.kn")
                programs = data["programs"][task]
                self.assertEqual(set(programs), set(FILL_NAMES.values()))
                for name, item in programs.items():
                    path = folder / name
                    self.assertEqual(item["source"], digest(path))
                    self.assertEqual(item["tokens"], len(enc.encode(path.read_text())))
                self.assertLess(programs["fast.kn"]["tokens"], programs["fast.c"]["tokens"])
                self.assertLess(programs["fast.kn"]["bytes"], programs["prior.kn"]["bytes"])
                self.assertEqual(subprocess.check_output(["build/metalfmt", src]), src.read_bytes())
                if digest(Path("metal")) == data["metal"]:
                    exe = folder / "main"
                    subprocess.run(["./metal", "build", src, "--opt", "--io", "-o", exe],
                                   check=True, timeout=20)
                    self.assertEqual(digest(exe), programs["fast.kn"]["artifact"])
