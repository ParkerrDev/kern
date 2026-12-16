"""Check the matched repeat, including the identity of the previous program."""
import json
import unittest

from . import short_digits, short_skip
from .listing import intervals


class ShortSkip(unittest.TestCase):
    def test_replay(self):
        for study in (short_skip.first, short_skip.study):
            with self.subTest(archive=study.archive):
                self.check_archive(study)

    def check_archive(self, study):
        data = json.loads(study.archive.read_bytes())
        previous = json.loads(short_digits.ARCHIVE.read_bytes())
        for key in ("inputs", "commands", "fixture", "flags", "rounds", "warmup", "seed"):
            self.assertEqual(data[key], previous[key])
        self.assertEqual(data["binaries"]["previous"], previous["binaries"]["lfields"])
        self.assertEqual(data["binaries"]["bawk"], previous["binaries"]["bawk"])
        _, table = study.report(data)
        self.assertEqual(len(table.splitlines()), 169)
        self.assertEqual(table, study.archive.with_suffix(".csv").read_text())
        self.assertEqual(data["intervals"], intervals(data, tuple(study.jobs), study.names))

    def test_rejections(self):
        for key in short_skip.PINS:
            with self.subTest(key=key):
                data = json.loads(short_skip.ARCHIVE.read_bytes())
                data[key] = {}
                with self.assertRaises(ValueError):
                    short_skip.study.checked(data)
        data = json.loads(short_skip.ARCHIVE.read_bytes())
        del data["samples"][2]["forward"]["Blood"]
        with self.assertRaises(ValueError):
            short_skip.study.checked(data)
