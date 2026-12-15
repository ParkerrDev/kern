"""Check the independent ranking oracle and its tie boundaries."""
import json
from pathlib import Path
import tempfile
import unittest

from evaluation.cli import paired, ranked_inputs as ranked


class Ranked(unittest.TestCase):
    def test_commands(self):
        commands = ranked.commands()
        self.assertEqual(paired.fingerprint(commands), ranked.PINS["commands"])
        self.assertEqual(len(commands), 12)
        for pair in commands.values():
            self.assertEqual(pair["Blood"][1:], pair["SlopLang"][1:])

    def test_alias_counts(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            (root / "xy").mkdir()
            (root / "x").mkdir()
            first = root / "xy/b"
            first.write_bytes(b"abcdef")
            (root / "x/f").hardlink_to(first)
            for links in (False, True):
                totals, rows = ranked.inventory(root, links)
                self.assertEqual(totals["file_count"], 2)
                self.assertEqual(totals["apparent_bytes"], 12 if links else 6)
                self.assertEqual(rows["xy"][2:4], [6 if links else 0, 1])
                self.assertEqual(rows["x"][2:4], [6, 1])

    def test_cutoff(self):
        rows = {name: ["file", 0, size, 1, 1] for name, size in zip("abcd", (3, 2, 2, 1))}
        expected = ranked.Expected(dict(apparent_bytes=8), rows, True, 2, None)
        def line(names):
            result = [dict(path="tree/"+n, **expected.valid["tree/"+n]) for n in names]
            return json.dumps(dict(**expected["summary"], scan_ms=1, top_dirs=[],
                                   top_files=result, entries=result)).encode()
        for valid in ("ab", "ac"):
            ranked.verify(line(valid), "case", expected)
        for bad in ("aa", "ba", "bc", "a"):
            with self.assertRaises(ValueError):
                ranked.verify(line(bad), "case", expected)
        for key, value in (("total_bytes", 7), ("total_entries", 0), ("truncated", 1), ("scan_ms", -1),
                           ("scan_ms", None), ("scan_ms", True)):
            with self.assertRaises(ValueError):
                ranked.verify(json.dumps({**json.loads(line("ab")), key: value}).encode(), "case", expected)
        with self.assertRaises(ValueError):
            ranked.verify(line("ab").replace(b'"items": 1', b'"items": 2'), "case", expected)
        with self.assertRaises(ValueError):
            ranked.verify(line("ab").replace(b'"items": 1', b'"items": 1,"items": 1'), "case", expected)
