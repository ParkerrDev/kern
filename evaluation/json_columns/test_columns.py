"""Recreate the frozen inputs and output bytes independently of jq and bjq."""
from collections import Counter
from io import StringIO
import json
from math import comb, isfinite
import unittest

from evaluation.json_columns import run


def selected(row, path):
    for name in path.split("."):
        if not isinstance(row, dict):
            return None
        row = row.get(name)
    return row


def encode(value, mode):
    if value is None:
        return ""
    if not isinstance(value, str):
        return json.dumps(value)
    if mode == "csv":
        return '"' + value.replace('"', '""') + '"'
    return value.translate({9: r"\t", 10: r"\n", 13: r"\r", 92: r"\\"})


def output(records, paths, mode):
    if mode == "count":
        return f"{len(records)}\n".encode()
    if mode == "raw":
        return "".join(r["name"]+"\n" for r in records).encode()
    sep = "," if mode == "csv" else "\t"
    return "".join(sep.join(encode(selected(row, path), mode) for path in paths)+"\n"
                   for row in records).encode()


class TestColumns(unittest.TestCase):
    first = False
    prefix = "run"
    seeds = (16824, 16825)
    image = "5ee45d810ab10996fc7a081fd182baa86526708ce5c14a49e82c282fdd7a6cdc"
    source = "87eabafed40186c15c78d9bc00e9b3c7533097df5ad400fa06509a5df453f7f1"

    @classmethod
    def setUpClass(cls):
        cls.sessions = [json.loads((run.HERE/f"{cls.prefix}{i}.json").read_text()) for i in (1, 2)]

    def test_fixture(self):
        for name, paths in run.PATHS.items():
            source = run.fixture(name)
            records = [json.loads(line) for line in source.splitlines()]
            self.assertEqual(len(records), 32768)
            for session in self.sessions:
                self.assertEqual(session["pins"][name], run.signature(source))
            for key, (fixture, mode) in run.JOBS.items():
                if name == fixture:
                    signature = run.signature(output(records, paths, mode))
                    for session in self.sessions:
                        self.assertEqual(session["outputs"][key], signature)

    def test_launches(self):
        for seed, session in zip(self.seeds, self.sessions, strict=True):
            self.assertFalse(session["scored"])
            self.assertEqual(session["base"], run.BASE)
            self.assertEqual(session["flags"], run.FLAGS)
            self.assertEqual((session["seed"], session["cpu"], session["nice"]), (seed, 26, 15))
            self.assertEqual((session["warmup"], session["rounds"]), (2, 30))
            self.assertEqual(session["columns"], ["wall_ms", "cpu_ms", "peak_kib"])
            self.assertEqual(session["commands"], {k: run.commands(k) for k in run.JOBS})
            self.assertEqual(session["pins"]["blood"][1], run.BJQ)
            self.assertEqual(session["pins"]["old"][1], run.OLD)
            self.assertEqual(session["pins"]["source"][1], self.source)
            timer = run.ROOT/"evaluation/distance/measure.c"
            self.assertEqual(session["pins"]["timer"], run.signature(timer.read_bytes()))
            self.assertEqual(session["pins"]["compiler"][1],
                             "b62c2d8e7f087f71e0fccd60c9679fcd1008869f96a2697ce0516609396385ac")
            self.assertEqual(session["pins"]["previous"][1],
                             "7d5a80ede00c700c47563a79485604a0f794712566de34f1ab567b5a4c34a068")
            self.assertEqual(session["pins"]["metal"][1], self.image)
            positions = Counter()
            for i, (row, expected) in enumerate(zip(session["trials"], run.schedule(seed), strict=True)):
                key, order, *samples = row
                self.assertEqual((key, order), expected)
                self.assertCountEqual(order, run.commands(key))
                for j, (program, sample) in enumerate(zip(order, samples, strict=True)):
                    self.assertEqual(len(sample), 3)
                    self.assertTrue(all(isfinite(x) and x > 0 for x in sample))
                    if i >= 2*len(run.JOBS):
                        positions[key, program, j] += 1
            for key in run.JOBS:
                programs = run.commands(key)
                for program in programs:
                    for j in range(len(programs)):
                        self.assertEqual(positions[key, program, j], 30//len(programs))

    def test_summary(self):
        self.assertEqual(self.sessions[0]["pins"], self.sessions[1]["pins"])
        out = StringIO()
        run.report(out, self.first)
        archive = "first.csv" if self.first else "medians.csv"
        self.assertEqual(out.getvalue(), (run.HERE/archive).read_text())
        count = len(out.getvalue().splitlines())-1
        self.assertEqual(count, 72)
        self.assertLess(count*2*sum(comb(30, i) for i in range(5))/2**30, .005)


class TestFirst(TestColumns):
    first = True
    prefix = "first"
    seeds = (16822, 16823)
    image = "e3ddf75bcd6eab7cff5e7241efa421e67a116917829bd6c592be111f8a908267"
    source = "8b291a5976a005b78586fe7c43edc2855d22ed48f79b99f17db13b4cae629974"

    def test_controls(self):
        other = json.loads((run.HERE/"run1.json").read_text())
        for session in self.sessions:
            for key in ("outputs", "commands", "flags", "base", "jq", "python"):
                self.assertEqual(session[key], other[key])
        for name, value in other["pins"].items():
            if name in ("source", "metal"):
                self.assertNotEqual(value, self.sessions[0]["pins"][name])
            else:
                self.assertEqual(value, self.sessions[0]["pins"][name])
