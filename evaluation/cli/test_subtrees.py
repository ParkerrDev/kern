"""Small controls for independent per-directory accounting."""
from pathlib import Path
import tempfile
import unittest

from evaluation.cli import branches, paired, subtree_inputs as reports


class DirectoryReports(unittest.TestCase):
    def test_command_parity(self):
        commands = reports.commands()
        self.assertEqual(paired.fingerprint(commands), reports.PINS["commands"])
        self.assertEqual(len(commands), 10)
        for key, pair in commands.items():
            self.assertEqual(pair["SlopLang"][1:], pair["Blood"][1:])
            self.assertEqual(pair["source"], reports.JOBS[key][0])

    def test_two_workers(self):
        single = reports.commands()
        parallel = branches.commands()
        self.assertEqual(paired.fingerprint(parallel), branches.PINS["commands"])
        self.assertEqual(single.keys(), parallel.keys())
        for key, pair in parallel.items():
            self.assertEqual(pair["source"], single[key]["source"])
            for name in branches.NAMES:
                self.assertEqual(pair[name], [*single[key][name][:2], "2", *single[key][name][3:]])

    def test_minimum_path(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            for sub in ("z", "a/inner", "a-z"):
                (root / sub).mkdir(parents=True)
            (root / "z/data").write_bytes(b"123")
            for name in ("a/inner/c", "a-z/b", "q"):
                (root / name).hardlink_to(root / "z/data")
            # '-' sorts before '/'. Directory order alone gives the wrong owner.
            (root / "a/s").symlink_to("../z")
            result = reports.directory_totals(root)
            self.assertEqual(result[b""][1:], [7, 16])
            self.assertEqual(result[b"a"][1:], [4, 7])
            self.assertEqual(result[b"a-z"][1:], [3, 3])
            self.assertEqual(result[b"z"][1:], [0, 3])
            summary = reports.expected(result, "bytes", 1)
            raw = b"0\ttree/z\n7\ttree\n3\ttree/a-z\n4\ttree/a\n"
            paired.verify(raw, "depth", summary)
            for bad in (raw[:-1], raw.replace(b"3\t", b"0\t"), raw.replace(b"/z", b"/a")):
                with self.assertRaises(ValueError):
                    paired.verify(bad, "depth", summary)

    def test_round_each_directory_once(self):
        rows = {b"": [1024, 0, 0], b"a": [512, 0, 0], b"b": [512, 0, 0]}
        paired.verify(b"1\ttree\n1\ttree/a\n1\ttree/b\n", "disk", reports.expected(rows, "disk", 1))
        paired.verify(b"1\ttree\n", "root", reports.expected(rows, "disk", 0))
