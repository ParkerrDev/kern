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
    "decimal1.json": "d3bbd63681e20cb163f3c341fa9f81f1a423ef07932297402e708bae3b0f9c46",
    "decimal2.json": "e19fe4d67b62f4ebd7d42582a921650bda3f1d6004843fd1d8c322ea5542db86",
    "advance1.json": "8352e9d1e53ad469c86df72fc214053adc54c45eb7be67e158eea6ca8920ef02",
    "advance2.json": "e5a54b04aa59b5f97b6c90e0e2b45a980954da025b37e050cd876079bcadabb1",
    "dist1.json": "01499dd69d4854f438ca8c3b87008b2d16a8b5b7781b987d6407056c87290b52",
    "dist2.json": "8a879c7ae6a1980e0ce0f09bb6bd2e4420aeeb966db0476ca1ab7c539ad23727",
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
                "propext": "emptyCounts",
                "propext, Quot.sound": "once decode invalidZero",
                "propext, Classical.choice, Quot.sound": (
                    "remainder ring pair resume wrap result bounds bias seed survivor shiftedBound "
                    "decimalPair decimalBound decimalExact"
                ),
            })

    def test_archives(self):
        for name, image in ARCHIVES.items():
            self.assertEqual(digest(run.HERE / name), image)
        from . import advance
        for stem, module in (("run", run), ("jump", follow), ("advance", advance)):
            first = read(1, stem)
            expected_compiler = read(1, "paired")["metal"] if stem == "advance" else read(1)["versions"]["Metal"]
            self.assertEqual(first["versions"]["Metal"], expected_compiler)
            for key in ("meter", "cpu", "nice"):
                self.assertEqual(first[key], read(1)[key])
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

    def test_distribution(self):
        from . import distribution as dist
        for i in (1, 2):
            data, base = read(i, "dist"), read(i, "advance")
            self.assertEqual(data["session"], i)
            self.assertEqual(data["inputs"], dist.inputs(i))
            self.assertEqual(data["host"]["acceptance"], "NOT_RUN")
            for key in ("versions", "meter", "cpu", "nice", "columns"):
                self.assertEqual(data[key], base[key])
            self.assertEqual(data["scripts"], dict(base["scripts"], **{
                "distribution.py": digest(Path(dist.__file__))}))
            self.assertEqual(set(data["programs"]), set(run.NAMES))
            for name, record in data["programs"].items():
                self.assertEqual(record["source"], base["programs"]["decode"][name]["source"])
                image, size = builds(base, "decode", name)[0]
                self.assertEqual(record["bytes"], size)
                if not name.endswith(".pmr"):
                    self.assertEqual(record["artifact"], image)
            expected = [(g, p, k, n, y) for g, p, k, n, _, y in dist.trials(i)]
            self.assertEqual(len(expected), 1360)
            self.assertEqual([(*r[:4], r[-1]) for r in data["runs"]], expected)
            self.assertTrue(all(len(r) == len(run.COLUMNS) and r[4] > 0 for r in data["runs"]))
            for group in dist.GROUPS:
                cases = dist.samples(group, i)
                self.assertEqual(len(set(cases)), 40)
                for text, y in cases:
                    self.assertEqual(y == 0, group in ("early", "late"))
                    if group == "tens":
                        self.assertEqual(y, 1)
                    if group == "early":
                        self.assertTrue(text.startswith("30"))
                    if group == "late":
                        self.assertTrue(text.endswith("30"))

    def test_decimal(self):
        from . import decimal
        for session in (1, 2):
            data, control = read(session, "decimal"), read(session, "advance")
            self.assertEqual(data["session"], session)
            self.assertEqual(data["host"]["acceptance"], "NOT_RUN")
            for key in ("versions", "meter", "cpu", "nice", "tiktoken"):
                self.assertEqual(data[key], control[key])
            for key, value in decimal.metadata(session).items():
                if key != "tiktoken":
                    self.assertEqual(data[key], value)
            programs = data["programs"]
            self.assertLess(programs["new.kn"]["tokens"], programs["new.c"]["tokens"])
            self.assertLess(programs["new.kn"]["tokens"], read(1)["programs"]["decode"]["new.c"]["tokens"])
            self.assertEqual(len(data["runs"]), 2040)
            for row, trial in zip(data["runs"], decimal.trials(session), strict=True):
                group, phase, k, name, _, y = trial
                self.assertEqual(row[:4], [group, phase, k, name])
                self.assertEqual(len(row), len(run.COLUMNS))
                self.assertGreater(row[4], 0)
                if phase != "Build":
                    self.assertEqual(row[-1], y)
            for name, program in programs.items():
                images = builds(data, "decode", name)
                self.assertEqual(images, [images[0]]*9)
                self.assertEqual(len(images[0][0]), 64)
                self.assertGreater(images[0][1], 0)
                if not name.endswith(".pmr"):
                    self.assertEqual(images, builds(read(1, "decimal"), "decode", name))
                if name.startswith("old."):
                    peer = "new."+name[4:]
                    self.assertEqual(program, control["programs"]["decode"][peer])
                    if not name.endswith(".pmr"):
                        self.assertEqual(images, builds(control, "decode", peer))

    def test_oracle(self):
        rings = dict(samples("josephus"))
        for s, y in run.fixtures("josephus")+run.fresh("josephus"):
            self.assertEqual(rings[s], y)

    def test_images(self):
        from . import advance, decimal, distribution
        for task in run.TASKS:
            rows = samples(task)
            forms = [("run", name, run.source(task, name)) for name in ("old.kn", "new.kn")]
            if task == "josephus":
                forms.append(("jump", "new.kn", follow.source("new.kn")))
            else:
                forms.append(("decimal", "new.kn", decimal.source("new.kn").read_text()))
                for i in (1, 2):
                    for group in distribution.GROUPS:
                        rows.extend(distribution.samples(group, i))
            forms.extend(("advance", n, advance.source(task, n).read_text()) for n in ("old.kn", "new.kn"))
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
