"""Reconstruct all comparisons and check that the study rejects changed inputs."""
import json
from pathlib import Path
import unittest

from . import short_digits as digits
from .listing import intervals


class ShortDigits(unittest.TestCase):
    def test_replay(self):
        data = json.loads(digits.ARCHIVE.read_bytes())
        study = digits.study
        _, csv = study.report(data)
        self.assertEqual(len(csv.splitlines()), 169)
        self.assertEqual(csv, Path("bench/cli-short-digits.csv").read_text())
        self.assertEqual(data["intervals"], intervals(data, tuple(study.jobs), study.names))

    def test_rejections(self):
        for key in digits.PINS:
            with self.subTest(key=key):
                data = json.loads(digits.ARCHIVE.read_bytes())
                data[key] = {}
                with self.assertRaises(ValueError):
                    digits.study.checked(data)
        data = json.loads(digits.ARCHIVE.read_bytes())
        data["samples"].pop()
        with self.assertRaises(ValueError):
            digits.study.checked(data)
        data = json.loads(digits.ARCHIVE.read_bytes())
        data["samples"][0] = dict(reversed(data["samples"][0].items()))
        with self.assertRaises(ValueError):
            digits.study.checked(data)
