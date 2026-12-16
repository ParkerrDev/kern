"""Check the matched repeat, including the identity of the previous program."""
import json
import unittest

from . import short_skip, shared_decimal
from .listing import intervals


class SharedDecimal(unittest.TestCase):
    def test_replay(self):
        self.check_archive(shared_decimal.first, 41732)
        self.check_archive(shared_decimal.study, 41712)
        first = json.loads(shared_decimal.first.archive.read_bytes())
        final = json.loads(shared_decimal.study.archive.read_bytes())
        self.assertEqual(first["sources"], final["sources"])
        self.assertEqual(first["binaries"]["previous"], final["binaries"]["previous"])

    def check_archive(self, study, size):
        data = json.loads(study.archive.read_bytes())
        previous = json.loads(short_skip.ARCHIVE.read_bytes())
        for key in ("inputs", "commands", "fixture", "flags", "rounds", "warmup", "seed"):
            self.assertEqual(data[key], previous[key])
        self.assertEqual(data["binaries"]["previous"][1], 41776)
        self.assertEqual(data["binaries"]["lfields"][1], size)
        self.assertNotEqual(data["binaries"]["previous"][0], data["binaries"]["lfields"][0])
        self.assertEqual(data["binaries"]["bawk"], previous["binaries"]["bawk"])
        _, table = study.report(data)
        self.assertEqual(len(table.splitlines()), 169)
        self.assertEqual(table, study.archive.with_suffix(".csv").read_text())
        self.assertEqual(data["intervals"], intervals(data, tuple(study.jobs), study.names))

    def test_rejections(self):
        for key in shared_decimal.PINS:
            with self.subTest(key=key):
                data = json.loads(shared_decimal.ARCHIVE.read_bytes())
                data[key] = {}
                with self.assertRaises(ValueError):
                    shared_decimal.study.checked(data)
        data = json.loads(shared_decimal.ARCHIVE.read_bytes())
        del data["samples"][2]["forward"]["Blood"]
        with self.assertRaises(ValueError):
            shared_decimal.study.checked(data)
