"""Integrity tests for the archive, inference and both static pages."""

import copy
import gzip
import json
from math import comb
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import unittest
import zipfile

from .analysis import cutoff, direction, fold, holm, paired, sensitivity
from .build import LANGS, sha
from .catalog import SURVEY, SITE
from .report import RUNS, validate, latest, TASKS


class Statistics(unittest.TestCase):
    def test_exact(self):
        self.assertEqual(cutoff(24, 18), 4)
        self.assertEqual(cutoff(8, 18), -1)
        test = paired([0.5] * 20 + [1.1] * 4, [0.5, 0.5], 18)
        self.assertEqual(test["p"], 2 * sum(comb(24, i) for i in range(5)) / 2**24)
        self.assertEqual(test["interval"], [0.5, 0.5])
        self.assertEqual(
            sensitivity(24, 18), dict(needed=20, power=[0.459877, 0.914925])
        )
        self.assertEqual(
            holm(dict(a=0.03, b=0.01, c=0.011, d=1)), dict(b=0.04, c=0.04, a=0.06, d=1)
        )

    def test_guardrails(self):
        for values in ([1] * 24, [0.8] * 12 + [1.2] * 12):
            result = paired(values, [1, 1], 18)
            self.assertEqual(result["p"], 1)
            self.assertEqual(direction(dict(**result, adjusted=1)), "uncertain")
        result = paired([0.8] * 24, [0.8, 1.01], 18)
        result["adjusted"] = 0.001
        self.assertEqual(direction(result), "uncertain")
        result["sessions"] = [0.8, 0.9]
        self.assertEqual(direction(result), "lower")
        result["interval"] = [0.8, 1]
        self.assertEqual(direction(result), "uncertain")


class Publication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.history = latest(reversed(sorted(RUNS.glob("*.json.gz"))))

    def test_incomplete_or_corrupt(self):
        for field, value in ((-1, "0" * 64), (4, 0), (3, "extra"), (2, 0)):
            with self.subTest(field=field):
                row = self.data["rows"][0].copy()
                row[field] = value
                with self.assertRaises(ValueError):
                    validate({**self.data, "rows": [row, *self.data["rows"][1:]]})
        with self.assertRaises(ValueError):
            validate({**self.data, "rows": self.data["rows"][:-1]})
        entries = copy.deepcopy(self.data["entries"])
        entries["C"]["sources"]["Suite.c"] = "f" * 64
        with self.assertRaises(ValueError):
            validate({**self.data, "entries": entries})

    def test_latest_by_finish_and_validate_older_runs(self):
        previous = next(iter(self.history))
        finish = datetime.fromisoformat(self.data["finished"]) + timedelta(seconds=1)
        updated = {**self.data, "finished": finish.isoformat()}
        with tempfile.TemporaryDirectory() as folder:
            new = Path(folder) / validate(updated)
            new.write_bytes(gzip.compress(json.dumps(updated).encode()))
            chosen, history = latest([new, RUNS / previous])
            self.assertEqual(list(history), [new.name, previous])
            self.assertEqual(chosen["finished"], finish.isoformat())
            old = Path(folder) / previous
            old.write_bytes(
                gzip.compress(json.dumps({**self.data, "rows": []}).encode())
            )
            with self.assertRaises(ValueError):
                latest([new, old])

    def test_raw(self):
        name = next(iter(self.history))
        raw = (RUNS / name).read_bytes()
        self.assertEqual(sha(raw), self.history[name]["sha256"])
        self.assertEqual(len(json.loads(gzip.decompress(raw))["rows"]), 18240)
        rows = self.data["rows"]
        original = fold(rows)
        altered = [[*r[:4], 10**15, *r[5:]] if r[2] < 0 else r for r in rows]
        self.assertEqual(fold(altered), original)
        altered[19] = altered[19].copy()
        altered[19][6] = 0
        self.assertIsNone(fold(altered)["overall"][altered[19][3]][2])
        self.assertEqual(len(original["families"]), 24)
        self.assertEqual(set(original["tasks"]), set(TASKS))
        self.assertEqual(len(original["tests"]), 18)

    def test_artifacts(self):
        with zipfile.ZipFile(SITE / "matched-sources.zip") as files:
            for lang, ext in LANGS.items():
                for path, digest in self.data["entries"][lang]["sources"].items():
                    self.assertEqual(sha(files.read(ext + "/" + path)), digest)
        report = json.loads(
            (SITE / "matched-data.js").read_text().split(" = ", 1)[1].rstrip(";\n")
        )
        self.assertTrue(set(SURVEY) <= report["groups"].keys())
        self.assertEqual(report["measured"] * report["batch"], 2334720)
        self.assertEqual(report["history"], self.history)
        for filename in ("leaderboard.html", "index.html"):
            page = (SITE / filename).read_text()
            self.assertIn("96 programs. 19 languages.", page)
            self.assertIn(
                "matched-data.js?v="
                + sha((SITE / "matched-data.js").read_bytes())[:12],
                page,
            )
