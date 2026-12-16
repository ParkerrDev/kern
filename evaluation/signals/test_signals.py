"""Check the archived schedules and the two adjacent-byte computations."""
from itertools import batched, product
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

import tiktoken

from evaluation.arithmetic.run import trials
from evaluation.field.cases import answer, fixtures
from evaluation.field.run import digest
from evaluation.renewal.cases import fresh
from . import run, vector
from .run import HERE, TASKS
from .summary import read


def samples(task):
    rng = random.Random("signals/"+task)
    inputs = [s for s, _ in fixtures(task)+fresh(task)]
    inputs += ["".join(chars) for n in range(4) for chars in product("0123456789", repeat=n)]
    for n in range(257):
        inputs.extend(["9"*n, ("09"*128)[:n], "".join(rng.choices("0123456789", k=n))])
    rng.shuffle(inputs)
    return [(s, answer(task, s)) for s in inputs]


class Signals(unittest.TestCase):
    def test_proof(self):
        sys.path.insert(0, str(HERE.parents[1] / "tests"))
        try:
            from call_registers import replay_model
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as tmp:
            replay_model(Path(tmp), "AdjacentSignals", {
                "propext, Quot.sound": "variation smooth start",
                "propext, Classical.choice, Quot.sound": "slices",
                "": "empty",
            })

    def test_archives(self):
        enc = tiktoken.get_encoding("o200k_base")
        first = read(1)
        for module, stem in ((run, "session"), (vector, "vector")):
            one = json.loads((HERE / f"{stem}1.json").read_text())
            for session in (1, 2):
                data = json.loads((HERE / f"{stem}{session}.json").read_text())
                self.assertEqual(data["session"], session)
                self.assertEqual(data["host_observation"]["acceptance"], "NOT_RUN")
                self.assertEqual(data["programs"], one["programs"])
                for key in ("metal", "go", "gcc", "timer", "cpu", "nice", "encoding", "tiktoken"):
                    self.assertEqual(data[key], first[key])
                schedule = trials(session, **module.DESIGN)
                expected = [(t, p, k, n, y) for t, p, k, n, _, y in schedule]
                self.assertEqual(len(expected), 426 * len(module.DESIGN["tasks"]))
                self.assertEqual([(*r[:4], r[-1]) for r in data["runs"]], expected)
                self.assertTrue(all(len(r) == 11 and r[4] > 0 for r in data["runs"]))
            self.assertEqual(one["encoding"], enc.name)
            self.assertEqual(set(one["programs"]), set(module.DESIGN["tasks"]))
            for task, records in one["programs"].items():
                self.assertEqual(set(records), set(module.NAMES))
                with tempfile.TemporaryDirectory() as tmp:
                    folder = Path(tmp)
                    module.sources(folder, task)
                    for name, record in records.items():
                        path = folder / name
                        self.assertEqual(record["source"], digest(path))
                        self.assertEqual(record["tokens"], len(enc.encode(path.read_text())))
                        if name != "sse2.c":
                            self.assertEqual(record, first["programs"][task][name])
                self.assertLess(records["candidate.kn"]["tokens"], records["candidate.c"]["tokens"])

    def test_replies(self):
        for task in TASKS:
            rows = samples(task)
            src = HERE / task / "candidate.kn"
            self.assertEqual(subprocess.check_output(["build/metalfmt", src]), src.read_bytes())
            with tempfile.TemporaryDirectory(dir="build") as tmp:
                exe = Path(tmp) / "signal"
                single = Path(tmp) / "single.kn"
                text = src.read_text().replace("    say(total);", "")
                single.write_text(text.replace("pos += 1;", "say(total); total = 0; pos += 1;"))
                for tool, arch, runner in (("./metal", "x86_64", []),
                                           ("./metal-cross", "aarch64", ["qemu-aarch64-static"])):
                    for flags in ([], ["--opt"]):
                        for path in (single, src):
                            cmd = [tool, "build", path, "--io", "--target", arch, *flags, "-o", exe]
                            subprocess.run(cmd, check=True, timeout=20)
                            image = digest(exe)
                            subprocess.run([*cmd, "--map"], check=True, timeout=20)
                            self.assertEqual(image, digest(exe))
                            if arch == "x86_64" and flags and path == src:
                                data = read(1)
                                if data["metal"] == digest(Path("metal")):
                                    self.assertEqual(image, data["programs"][task]["candidate.kn"]["artifact"])
                            for batch in batched(rows, 512):
                                args, values = zip(*batch, strict=True)
                                expected = values if path == single else [sum(values)]
                                result = subprocess.run([*runner, exe, *args], capture_output=True,
                                                        timeout=20, check=True)
                                self.assertEqual(result.stderr, b"")
                                self.assertEqual(result.stdout, "".join(f"{x}\n" for x in expected).encode())
                        bad = subprocess.run([*runner, exe, "99", "0"*257], capture_output=True, timeout=10)
                        self.assertEqual((bad.returncode, bad.stdout), (2, b""))
                        self.assertIn(b"task failed", bad.stderr)
