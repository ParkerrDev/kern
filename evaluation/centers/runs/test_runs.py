"""Verify the interval partition, checked binaries and paired trials."""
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
from evaluation.renewal.test_count import read
from . import compact, study
from .study import HERE, TASK


def intervals(text):
    i = 0
    while i < len(text):
        r = i
        while r < len(text) and text[i] == text[r]:
            r += 1
            for k in range(i, r):
                yield k, r
        l, i = i-1, r
        while l >= 0 and r < len(text) and text[l] == text[r]:
            yield l, r+1
            l, r = l-1, r+1


def binary():
    for n in range(11):
        for row in product(b"ab", repeat=n):
            yield bytes(row)


class Runs(unittest.TestCase):
    def test_intervals(self):
        for text in binary():
            expected = [(i,j) for i in range(len(text)) for j in range(i+1,len(text)+1)
                        if text[i:j] == text[i:j][::-1]]
            self.assertCountEqual(intervals(text), expected, text)

    def test_proof(self):
        sys.path.insert(0, str(HERE.parents[2] / "tests"))
        try:
            from call_registers import replay_model
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as tmp:
            replay_model(Path(tmp), "PalindromeRuns", {
                "propext, Quot.sound": "expand core triangle",
                "propext, Classical.choice, Quot.sound": "unique",
            })

    def test_replies(self):
        rng = random.Random(9727)
        strings = list(binary()) + [s.encode() for s, _ in fixtures(TASK)+fresh(TASK)]
        strings += [bytes(rng.choice((1, 65, 128, 255)) for _ in range(n)) for n in range(257)]
        strings += [b"a"*256, b"ab"*128, b"b"+b"a"*254+b"b"]
        rng.shuffle(strings)
        rows = [(s, answer(TASK, s)) for s in strings]
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            exe = Path(tmp)/"count"
            single = Path(tmp)/"each.kn"
            for name, pos, counter in (("runs.kn", "pos", "total"), ("short.kn", "p", "v")):
                src = HERE / name
                self.assertEqual(subprocess.check_output(["build/metalfmt", src]), src.read_bytes())
                text = src.read_text().replace(f"    say({counter});", "")
                single.write_text(text.replace(f"{pos} += 1;",
                                  f"say({counter}); {counter} = 0; {pos} += 1;"))
                for tool, arch, runner in (("./metal", "x86_64", []),
                                           ("./metal-cross", "aarch64", ["qemu-aarch64-static"])):
                    for flags in ([], ["--opt"]):
                        for path in (single, src):
                            cmd = [tool, "build", path, "--io", "--target", arch, *flags, "-o", exe]
                            subprocess.run(cmd, check=True, timeout=20)
                            image = digest(exe)
                            if arch == "x86_64" and flags and path == src:
                                stem = "result" if name == "runs.kn" else "compact"
                                report = json.loads((HERE / f"{stem}1.json").read_text())
                                if report["metal"] == digest(Path("metal")):
                                    self.assertEqual(image, report["programs"][TASK][name]["artifact"])
                            subprocess.run([*cmd, "--map"], check=True, timeout=20)
                            self.assertEqual(image, digest(exe))
                            for batch in batched(rows, 512):
                                args, values = zip(*batch, strict=True)
                                expected = values if path == single else [sum(values)]
                                reply = subprocess.run([*runner, exe, *args], capture_output=True,
                                                       check=True, timeout=20)
                                self.assertEqual(reply.stderr, b"")
                                self.assertEqual(reply.stdout, "".join(f"{y}\n" for y in expected).encode())
                        bad = subprocess.run([*runner, exe, "ok", "a"*257], capture_output=True, timeout=10)
                        self.assertEqual((bad.returncode, bad.stdout), (2, b""))
                        self.assertIn(b"task failed", bad.stderr)

    def test_reports(self):
        enc = tiktoken.get_encoding("o200k_base")
        controls = None
        for stem, module in (("result", study), ("compact", compact)):
            one = json.loads((HERE / f"{stem}1.json").read_text())
            self.assertEqual(one["metal"], read(1)["metal"])
            steps = {k: v for k, v in one["programs"][TASK].items() if k.startswith("steps.")}
            if controls is not None:
                self.assertEqual(steps, controls)
            controls = steps
            for session in (1, 2):
                d = json.loads((HERE / f"{stem}{session}.json").read_text())
                self.assertEqual(d["session"], session)
                self.assertEqual(d["host_observation"]["acceptance"], "NOT_RUN")
                for key in ("programs", "timer", "metal", "gcc", "go", "encoding", "cpu", "nice"):
                    self.assertEqual(d[key], one[key])
                expected = [(t,p,k,n,y) for t,p,k,n,_,y in trials(session, **module.DESIGN)]
                self.assertEqual(len(expected), 426)
                self.assertEqual([(*r[:4], r[-1]) for r in d["runs"]], expected)
                self.assertTrue(all(len(r) == 11 and r[4] > 0 for r in d["runs"]))
            self.assertEqual(one["encoding"], enc.name)
            records = one["programs"][TASK]
            self.assertEqual(set(records), set(module.NAMES))
            with tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                module.sources(folder, TASK)
                for name, record in records.items():
                    path = folder / name
                    self.assertEqual(digest(path), record["source"])
                    self.assertEqual(len(enc.encode(path.read_text())), record["tokens"])
                    if name.endswith(".kn"):
                        self.assertLess(record["tokens"], records[name[:-2]+"c"]["tokens"])
