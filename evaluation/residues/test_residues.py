"""Replay the schedules, the arithmetic proof and both native backends."""
from itertools import batched, product
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from evaluation.field.cases import answer
from evaluation.field.run import digest
from . import run, follow
from .summary import read, builds


ARCHIVES = {
    "jump1.json": "3f8bbcb632d4cb2bda74e7bb522015bf7312cd259fabcdf1c0b1b5e260c91f1a",
    "jump2.json": "f657e10da383e1faf43927bf44a4450e37fc21759ba97656537dec1bd29bf92b",
    "run1.json": "e95891f2edb9755cee0dc2887a4c0c62e1961d300a16ac4c88f6ed233e4f0f47",
    "run2.json": "144873f9b101ce59c92508f6281da633d9fa3ef71acf103ded9fcdc0a2056bbd",
}


def samples(task):
    if task == "josephus":
        rows = []
        v = 0
        for i in range(1, 5001):
            v = (v+7) % i
            rows.append((str(i), v))
        return rows
    digits = ["".join(p) for n in range(5) for p in product("012679", repeat=n)]
    digits += ["1"*n for n in range(257)] + ["2"*256, "10"*128, "27"*128]
    return run.fixtures(task)+run.fresh(task)+[(s, answer(task, s)) for s in digits]


class Residues(unittest.TestCase):
    def test_proof(self):
        sys.path.insert(0, str(run.HERE.parents[1] / "tests"))
        try:
            from call_registers import replay_model
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as tmp:
            replay_model(Path(tmp), "ResidueLoops", {
                "propext, Quot.sound": "once decode",
                "propext, Classical.choice, Quot.sound": "remainder ring pair resume wrap result bounds",
            })

    def test_archives(self):
        for name, image in ARCHIVES.items():
            self.assertEqual(digest(run.HERE / name), image)
        first = read(1)
        for stem, module in (("run", run), ("jump", follow)):
            meta = module.metadata()
            for session in (1, 2):
                data = read(session, stem)
                self.assertEqual(data["session"], session)
                self.assertEqual(data["host"]["acceptance"], "NOT_RUN")
                for key in ("versions", "meter", "cpu", "nice"):
                    self.assertEqual(data[key], first[key])
                for key, value in meta.items():
                    if key != "tiktoken":
                        self.assertEqual(data[key], value)
                tasks = list(meta["programs"])
                if session == 2:
                    tasks.reverse()
                rows = iter(data["runs"])
                self.assertEqual(len(data["runs"]), 680*len(tasks))
                for task in tasks:
                    for phase, k, name, _, y in run.trials(task, session):
                        row = next(rows)
                        self.assertEqual(row[:4], [task, phase, k, name])
                        self.assertEqual(len(row), len(run.COLUMNS))
                        self.assertGreater(row[4], 0)
                        if phase != "Build":
                            self.assertEqual(row[-1], y)
                    for name in run.NAMES:
                        image, size = builds(data, task, name)[0]
                        prior, length = builds(read(1, stem), task, name)[0]
                        self.assertEqual(length, size)
                        if not name.endswith(".pmr"):
                            self.assertEqual(image, prior)
                        self.assertEqual(len(image), 64)
                        self.assertGreater(size, 0)
                        self.assertEqual(builds(data, task, name), [[image, size]]*9)
                    records = meta["programs"][task]
                    for form in ("old", "new"):
                        self.assertLessEqual(records[form+".kn"]["tokens"], records[form+".c"]["tokens"])

    def test_oracle(self):
        rings = dict(samples("josephus"))
        for s, y in run.fixtures("josephus")+run.fresh("josephus"):
            self.assertEqual(rings[s], y)

    def test_images(self):
        for task in run.TASKS:
            rows = samples(task)
            forms = [("run", name, run.source(task, name)) for name in ("old.kn", "new.kn")]
            if task == "josephus":
                forms.append(("jump", "new.kn", follow.source("new.kn")))
            for stem, name, text in forms:
                with self.subTest(task=task, stem=stem, name=name), tempfile.TemporaryDirectory(dir="build") as tmp:
                    self.check_images(Path(tmp), text, rows, read(1, stem), task, name)

    def check_images(self, folder, text, rows, data, task, name):
        exe = folder / "main"
        src, single = folder / "main.kn", folder / "single.kn"
        src.write_text(text)
        single.write_text(text.replace("    say(total);", "").replace(
            "pos += 1;", "say(total); total = 0; pos += 1;"))
        self.assertEqual(subprocess.check_output(["build/metalfmt", src]), src.read_bytes())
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
                        if data["versions"]["Metal"] == digest(Path("metal")):
                            self.assertEqual(image, builds(data, task, name)[0][0])
                    for batch in batched(rows, 512):
                        args, values = zip(*batch, strict=True)
                        expected = values if path == single else [sum(values)]
                        result = subprocess.run([*runner, exe, *args], capture_output=True,
                                                timeout=20, check=True)
                        self.assertEqual(result.stderr, b"")
                        self.assertEqual(result.stdout, "".join(f"{x}\n" for x in expected).encode())
                bad = subprocess.run([*runner, exe, "99", "9"*257], capture_output=True, timeout=10)
                self.assertEqual((bad.returncode, bad.stdout), (2, b""))
                self.assertIn(b"task failed", bad.stderr)
