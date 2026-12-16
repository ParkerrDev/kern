"""Audit the column-distance trial order, expected outputs and proof inventory."""
from itertools import batched
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

import tiktoken

from evaluation.arithmetic.run import trials
from evaluation.field.cases import answer
from evaluation.field.run import digest
from .column import DESIGN, HERE, NAMES, TASK, controls


class Column(unittest.TestCase):
    def test_reports(self):
        enc = tiktoken.get_encoding("o200k_base")
        first = json.loads((HERE / "column1.json").read_text())
        for session in (1, 2):
            data = json.loads((HERE / f"column{session}.json").read_text())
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
            self.assertEqual(record["source"], digest(HERE / name))
            self.assertEqual(record["tokens"], len(enc.encode((HERE / name).read_text())))
        self.assertLessEqual(programs["column.kn"]["tokens"], programs["column.c"]["tokens"])

    def test_proof(self):
        sys.path.insert(0, str(HERE.parents[1] / "tests"))
        try:
            from call_registers import replay_model
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as tmp:
            replay_model(Path(tmp), "ColumnDistance", {
                "propext, Quot.sound": "step advance row",
                "propext, Classical.choice, Quot.sound": "initial bounds sharedIndex recover",
            })

    def test_replies(self):
        self.check_replies(HERE / "column.kn")

    def test_shared_index(self):
        self.check_replies(HERE / "shared/test.kn")

    def check_replies(self, src):
        rng = random.Random(51971645)
        inputs = [s.encode() for group, _ in controls() for s in group]
        inputs.extend(bytes(rng.choice((1, 97, 128, 255)) for _ in range(n)) for n in range(257))
        rng.shuffle(inputs)
        rows = [(s, answer(TASK, s)) for s in inputs]
        self.assertEqual(subprocess.check_output(["build/metalfmt", src]), src.read_bytes())
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            exe = Path(tmp) / "edit"
            each = Path(tmp) / "individual.kn"
            body = src.read_text().replace("    say(total);", "")
            each.write_text(body.replace("pos += 1;", "say(total); total = 0; pos += 1;"))
            for compiler, arch, runner in (("./metal", "x86_64", []),
                                           ("./metal-cross", "aarch64", ["qemu-aarch64-static"])):
                for flags in ([], ["--opt"]):
                    for path in (each, src):
                        subprocess.run([compiler, "build", path, "--target", arch, "--io",
                                        *flags, "-o", exe], check=True, timeout=30)
                        for batch in batched(rows, 512):
                            args, values = zip(*batch, strict=True)
                            expected = values if path == each else [sum(values)]
                            reply = subprocess.run([*runner, exe, *args], capture_output=True,
                                                   timeout=20, check=True)
                            self.assertEqual(reply.stderr, b"")
                            self.assertEqual(reply.stdout, "".join(f"{x}\n" for x in expected).encode())
                    bad = subprocess.run([*runner, exe, "ok", "x"*257], capture_output=True, timeout=10)
                    self.assertEqual((bad.returncode, bad.stdout), (2, b""))
                    self.assertIn(b"task failed", bad.stderr)
