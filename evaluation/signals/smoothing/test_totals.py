"""Replay cumulative smoothing over changing arguments and signed boundaries."""
from pathlib import Path
import subprocess
import tempfile
import unittest

import tiktoken

from evaluation.arithmetic.run import trials
from evaluation.field.run import digest
from evaluation.signals.summary import read
from evaluation.signals.test_signals import check_replies
from .run import FORMS, HERE, TASK, design, sources
from .summary import archive


class Totals(unittest.TestCase):
    def test_replies(self):
        for form in FORMS:
            check_replies(self, TASK, HERE / (form+".kn"), archive("run", 1))

    def test_overflow(self):
        limit = 2**63-1
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            path = Path(tmp) / "boundary.kn"
            exe = Path(tmp) / "boundary"
            for form in (*FORMS, "candidate"):
                body = (HERE / (form+".kn")).read_text()
                path.write_text(body.replace("var pos = 1;", f"var pos = 1; total = {limit-27};"))
                for compiler, arch, runner in (("./metal", "x86_64", []),
                                               ("./metal-cross", "aarch64", ["qemu-aarch64-static"])):
                    for flags in ([], ["--opt"]):
                        subprocess.run([compiler, "build", path, "--target", arch, "--io",
                                        *flags, "-o", exe], check=True, timeout=15)
                        for args in (["9999"], ["999", "", "9", "999", "999"]):
                            p = subprocess.run([*runner, exe, *args], capture_output=True, timeout=10)
                            self.assertEqual((p.returncode, p.stdout, p.stderr), (0, f"{limit}\n".encode(), b""))
                            for bad in ([*args, "111"], ["99999"]):
                                p = subprocess.run([*runner, exe, *bad], capture_output=True, timeout=10)
                                self.assertEqual((p.returncode, p.stdout), (2, b""))
                                self.assertIn(b"task failed", p.stderr)

    def test_archives(self):
        enc = tiktoken.get_encoding("o200k_base")
        known = dict(read(1)["programs"][TASK])
        first = archive("run", 1)
        self.assertEqual(first["metal"], read(1)["metal"])
        self.assertEqual(first["encoding"], enc.name)
        for stem in ("run", "prior"):
            opts = design(stem == "prior")
            for i in (1, 2):
                data = archive(stem, i)
                self.assertEqual(data["session"], i)
                self.assertEqual(data["host_observation"]["acceptance"], "NOT_RUN")
                for key in ("metal", "timer", "gcc", "go", "encoding", "cpu", "nice", "tiktoken"):
                    self.assertEqual(data[key], first[key])
                records = data["programs"][TASK]
                self.assertEqual(set(records), set(opts["names"]))
                with tempfile.TemporaryDirectory() as tmp:
                    folder = Path(tmp)
                    sources(folder, TASK)
                    for name, record in records.items():
                        src = folder / name
                        self.assertEqual(record["source"], digest(src))
                        self.assertEqual(record["tokens"], len(enc.encode(src.read_text())))
                        self.assertEqual(known.setdefault(name, record), record)
                expected = [(t,p,k,n,y) for t,p,k,n,_,y in trials(i, **opts)]
                self.assertEqual(len(expected), 426)
                self.assertEqual([(*r[:4], r[-1]) for r in data["runs"]], expected)
                self.assertTrue(all(len(r) == 11 and r[4] > 0 for r in data["runs"]))
        for form in FORMS:
            self.assertLess(known[form+".kn"]["tokens"], min(155, known[form+".c"]["tokens"]))
