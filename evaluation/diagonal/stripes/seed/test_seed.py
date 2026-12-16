"""Check stripe equivalence, native targets, source costs and paired schedules."""
from collections import Counter
from itertools import batched, pairwise, permutations
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import tiktoken

from evaluation.arithmetic.run import command, trials
from evaluation.field.run import digest, sha
from ..check import run
from .run import BLOCKS, SETS, HERE, NAMES, SIZES, STUDY, TASK, batches, source
from .summary import load


class Seed(unittest.TestCase):
    def test_proof(self):
        sys.path.insert(0, str(HERE.parents[3] / "tests"))
        try:
            from call_registers import replay_model
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as tmp:
            replay_model(Path(tmp), "SharedSeed", {
                "": "shared",
                "propext, Classical.choice, Quot.sound": "lane",
            })

    def test_outputs(self):
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            run(Path(tmp), HERE, "seed")

    def test_images(self):
        data = load(1)
        if digest(Path("metal")) != data["metal"]:
            self.skipTest("requires the measured compiler")
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            for name in NAMES:
                src = Path(tmp) / name
                src.write_text(source(name))
                exe = Path(tmp) / (name + ".bin")
                subprocess.run(command(src, exe), check=True, timeout=90)
                self.assertEqual(digest(exe), data["programs"][TASK][name]["artifact"])

    def test_sessions(self):
        pins = ("3e0b7a8b81e7c635722175a0dc385788cbbc847c65f6c36ce20a168f37bf9f58", "3965bf8824df511333c3c6c03c341abd92b237821b488877619027f1323aa3f1")
        enc = tiktoken.get_encoding("o200k_base")
        identity = {}
        for session, pin in enumerate(pins, 1):
            self.assertEqual(digest(HERE / f"run{session}.json.gz"), pin)
            data = load(session)
            self.assertEqual(data["session"], session)
            self.assertEqual(data["host_observation"]["acceptance"], "NOT_RUN")
            for key in ("metal", "cpu", "nice", "timer", "go", "gcc", "programs", "tiktoken",
                        "encoding", "columns", "batch_columns"):
                self.assertEqual(data[key], identity.setdefault(key, data[key]))
            items = data["programs"][TASK]
            self.assertEqual(set(items), set(NAMES))
            for name in NAMES:
                self.assertEqual(items[name]["source"], sha(source(name).encode()))
                self.assertEqual(items[name]["tokens"], len(enc.encode(source(name))))
            for form in ("stripe", "seed"):
                self.assertLess(items[form+".kn"]["tokens"], items[form+".c"]["tokens"])
            field = trials(session, tasks=(TASK,), names=NAMES, study=STUDY)
            for key, schedule, count in (("runs", field, 426), ("batches", batches(session), 1764)):
                rows = data[key]
                self.assertEqual(len(rows), count)
                self.assertEqual([(*r[:4], r[-1]) for r in rows],
                                 [(g, n, k, name, y) for g, n, k, name, _, y in schedule])
                self.assertTrue(all(len(r) == 11 and r[4] > 0 for r in rows))
            for group in SETS:
                for size in SIZES:
                    names = [name for g, n, k, name, *_ in data["batches"]
                             if (g, n) == (group, size) and k >= 0]
                    for i in range(6):
                        self.assertEqual(Counter(names[i::6]), {n: BLOCKS//6 for n in NAMES})
                    neighbors = Counter(pair for block in batched(names, 6) for pair in pairwise(block))
                    self.assertEqual(neighbors, {pair: BLOCKS//6 for pair in permutations(NAMES, 2)})
