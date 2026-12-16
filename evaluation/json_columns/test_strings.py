"""Check the input generator, independent output bytes, schedule and summary."""
import base64
from collections import Counter
import html
from io import StringIO
import json
from math import comb, isfinite
import unittest
from urllib.parse import quote

from evaluation.json_columns import run, strings
from evaluation.json_columns.test_columns import output


def encode(value, op):
    if op == "uri":
        return quote(value, safe="").encode()
    if op == "base64":
        return base64.b64encode(value.encode())
    if op == "html":
        return html.escape(value).replace("&#x27;", "&apos;").encode()
    raise ValueError(op)


class StringArchive:
    @classmethod
    def setUpClass(cls):
        cls.sessions = [json.loads((run.HERE/f"{cls.prefix}{i}.json").read_text()) for i in (1, 2)]

    def test_bytes(self):
        for name, field in self.study.FIELDS.items():
            data = self.study.fixture(name)
            records = [json.loads(line) for line in data.splitlines()]
            self.assertEqual(len(records), self.sizes.get(name, 32768))
            for session in self.sessions:
                self.assertEqual(session["pins"][name], run.signature(data))
            for key, (fixture, op) in self.study.JOBS.items():
                if name != fixture:
                    continue
                if op in ("raw", "csv"):
                    expected = output(records, run.PATHS[name], op)
                else:
                    expected = b"".join(encode(r[field], op)+b"\n" for r in records)
                for session in self.sessions:
                    self.assertEqual(session["outputs"][key], run.signature(expected))

    def test_runs(self):
        calls = {key: self.study.commands(key) for key in self.study.JOBS}
        self.assertEqual(len(calls), self.jobs)
        self.assertEqual(self.sessions[0]["pins"], self.sessions[1]["pins"])
        for seed, session in zip(self.seeds, self.sessions, strict=True):
            self.assertFalse(session["scored"])
            self.assertEqual(session["base"], self.study.BASE)
            self.assertEqual(session["commands"], calls)
            self.assertEqual(session["flags"], run.FLAGS)
            self.assertEqual((session["warmup"], session["rounds"]), (2, 30))
            self.assertEqual((session["seed"], session["cpu"], session["nice"]), (seed, 26, 15))
            self.assertEqual(session["columns"], ["wall_ms", "cpu_ms", "peak_kib"])
            for name, digest in self.digests.items():
                self.assertEqual(session["pins"][name][1], digest)
            timer = run.ROOT/"evaluation/distance/measure.c"
            self.assertEqual(session["pins"]["timer"], run.signature(timer.read_bytes()))
            positions = Counter()
            schedule = run.schedule(seed, calls)
            for i, (row, wanted) in enumerate(zip(session["trials"], schedule, strict=True)):
                key, order, *samples = row
                self.assertEqual((key, order), wanted)
                self.assertCountEqual(order, calls[key])
                for j, (program, sample) in enumerate(zip(order, samples, strict=True)):
                    self.assertEqual(len(sample), 3)
                    self.assertTrue(all(isfinite(x) and x > 0 for x in sample))
                    if i >= 2*len(calls):
                        positions[key, program, j] += 1
            for key, programs in calls.items():
                for program in programs:
                    for j in range(len(programs)):
                        self.assertEqual(positions[key, program, j], 30//len(programs))

    def test_summary(self):
        out = StringIO()
        run.write_report(out, self.prefix)
        self.assertEqual(out.getvalue(), (run.HERE/f"{self.prefix}.csv").read_text())
        count = len(out.getvalue().splitlines())-1
        self.assertEqual(count, self.intervals)
        self.assertLess(count*2*sum(comb(30, i) for i in range(5))/2**30, self.bound)


class TestStrings(StringArchive, unittest.TestCase):
    study = strings
    prefix = "strings"
    seeds = (16826, 16827)
    sizes = {"blocks": 256}
    jobs = 14
    intervals = 96
    bound = .01
    digests = {
        "blood": run.BJQ, "old": run.COLUMNS_SHA,
        "source": "9ef44ec3899ed1da41ac5ad0b21b4ec82e8f1b71f2eccc43752b0b1388d069ff",
        "compiler": "e2b2130d0df08e31be023f55a3618074f8950e25b71927d929b395cb33ad7256",
        "metal": "0db9e6bd71cdc5d73d58fce8c53b31817789d52832a42619f32fd80d864aab95",
        "previous": "5ee45d810ab10996fc7a081fd182baa86526708ce5c14a49e82c282fdd7a6cdc",
    }
