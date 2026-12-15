"""Frozen cases for separating fields on nonempty runs of spaces and tabs."""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

from evaluation.cli import paired, word_inputs as words


class Words(unittest.TestCase):
    def test_plan(self):
        pairs = words.commands()
        self.assertEqual(len(pairs), 15)
        self.assertEqual(paired.fingerprint(pairs), words.PINS["commands"])
        self.assertEqual({pair["stdin"] for pair in pairs.values()}, set(words.ROWS))
        for pair in pairs.values():
            self.assertEqual(pair["SlopLang"][:2], ["/lfields", "-w"])
            self.assertEqual(pair["Blood"][0], "/bawk")
            self.assertEqual(len(pair["Blood"]), 2)

    def test_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder)/"rows"
            source.write_bytes(b" \t\n a\tb c  \n0 \t1 2\t3  4 5 6 7\n  x y")
            fixture = words.oracle(source, "ragged")
            self.assertEqual(fixture["missing"], dict(count=3, unordered=False,
                sha256=sha256(b" \t\n a\tb c  \n  x y\n").hexdigest()))
            paired.verify(b"  \na  \n0 3 7\nx  \n", "ragged", fixture["ragged"])
            with self.assertRaises(ValueError):
                paired.verify(b"\na\n0 3 7\nx\n", "ragged", fixture["ragged"])

    def test_columns(self):
        for name, width in (("wide", 65), ("log", 8), ("long", 8)):
            for index in (0, 1, 10, 101, words.ROWS[name]-1):
                line = words.make_row(name, index)
                self.assertEqual(len(line.split()), width)
                self.assertNotIn(b"\n", line)
