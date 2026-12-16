"""Check CSV equivalence, native targets, source costs and paired schedules."""
from collections import Counter
from itertools import batched, pairwise, permutations
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import tiktoken

from evaluation.arithmetic.run import trials
from evaluation.field.cases import fixtures
from evaluation.field.run import digest, sha
from .check import records
from .run import BLOCKS, GROUPS, HERE, NAMES, SIZES, STUDY, TASK, batches, samples, source
from .summary import load


class Separator(unittest.TestCase):
    def test_proof(self):
        sys.path.insert(0, str(HERE.parents[2] / "tests"))
        try:
            from call_registers import replay_model
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as tmp:
            replay_model(Path(tmp), "CsvSeparator", {
                "": "flip",
                "propext, Quot.sound": "limit",
                "propext, Classical.choice, Quot.sound": "hit same bounds",
            })

    def test_pools(self):
        seen = {text for text, _ in fixtures(TASK)}
        for group in GROUPS:
            pool = {text for text, _ in samples(group)}
            self.assertEqual(len(pool), 40)
            self.assertTrue(seen.isdisjoint(pool))
            seen.update(pool)
            if group != "fresh":
                for text in pool:
                    self.assertEqual(len(text.encode()), 256)
                    self.assertEqual('"' in text, group == "mixed")

    def test_native(self):
        src = HERE / "fast.kn"
        self.assertEqual(subprocess.check_output(["build/metalfmt", src]), src.read_bytes())
        rows = list(records())
        self.assertEqual(len(rows), 1718)
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            exe = Path(tmp) / "csv"
            for compiler, arch, runner in (("./metal", "x86_64", []),
                                           ("./metal-cross", "aarch64", ["qemu-aarch64-static"])):
                for flags in ([], ["--opt"]):
                    cmd = [compiler, "build", src, "--target", arch, "--io", *flags, "-o", exe]
                    subprocess.run(cmd, check=True, timeout=10)
                    image = digest(exe)
                    subprocess.run([*cmd, "--map"], check=True, timeout=10)
                    self.assertEqual(image, digest(exe))
                    for block in batched(rows, 64):
                        args, values = zip(*block, strict=True)
                        out = subprocess.check_output([*runner, exe, *args], timeout=10)
                        self.assertEqual(out, f"{sum(values)}\n".encode())
                    bad = subprocess.run([*runner, exe, "x"*257], capture_output=True, timeout=10)
                    self.assertEqual((bad.returncode, bad.stdout), (2, b""))
                    self.assertIn(b"task failed", bad.stderr)

    def test_sessions(self):
        pins = ("688fa398a6d4d69d3f83edb1e11766a9c6efb31a24e01060c9dd915d9c29487a",
                "9ad403c720dcb56474a88c663f094ebe071ab13561ce48c0fa952c24313c8df1")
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
            for form in ("base", "fast"):
                self.assertLess(items[form+".kn"]["tokens"], items[form+".c"]["tokens"])
            field = trials(session, tasks=(TASK,), study=STUDY)
            for key, schedule, count in (("runs", field, 426), ("batches", batches(session), 1764)):
                rows = data[key]
                self.assertEqual(len(rows), count)
                self.assertEqual([(*r[:4], r[-1]) for r in rows],
                                 [(g, n, k, name, y) for g, n, k, name, _, y in schedule])
                self.assertTrue(all(len(r) == 11 and r[4] > 0 for r in rows))
            for group in GROUPS:
                for size in SIZES:
                    names = [name for g, n, k, name, *_ in data["batches"]
                             if (g, n) == (group, size) and k >= 0]
                    for i in range(6):
                        self.assertEqual(Counter(names[i::6]), {n: BLOCKS//6 for n in NAMES})
                    neighbors = Counter(pair for block in batched(names, 6) for pair in pairwise(block))
                    self.assertEqual(neighbors, {pair: BLOCKS//6 for pair in permutations(NAMES, 2)})
