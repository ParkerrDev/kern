"""Detect mismatched frame controls, missing blocks and rounding mistakes."""
import json
from pathlib import Path
import tempfile
import unittest

from groups_report import ARCHIVE as PROBE, identities
from repeated_report import ARCHIVE, controls, tables
from suffix_report import previous


class RepeatedRows(unittest.TestCase):
    def test_pinned_builds(self):
        for folder in (PROBE,ARCHIVE):
            record = json.loads((folder / "scene.json").read_text())
            hashes = record["sha256"]
            def check(values):
                if folder == PROBE:
                    identities(values)
                else:
                    controls(values,record["entries"])
            check(hashes)
            for name in ("Prior relaxed","Prior portable","Copy relaxed","Copy portable"):
                with self.subTest(folder=folder, name=name), self.assertRaises(ValueError):
                    check({**hashes,name:"0"*64})
            if folder == ARCHIVE:
                with self.assertRaises(ValueError):
                    controls(hashes,{"Rust portable":"missing"})
                old = hashes["Prior portable"]
                with self.assertRaises(ValueError):
                    check({**hashes,"Slop portable":old,"Copy portable":old})

    def test_order_and_blocks(self):
        record = json.loads((ARCHIVE / "scene.json").read_text())
        with tempfile.TemporaryDirectory(dir="build") as directory:
            def reject():
                (Path(directory) / "scene.json").write_text(json.dumps(record))
                with self.assertRaisesRegex(ValueError,"Invalid observations"):
                    list(tables(Path(directory),record["sha256"],record["sources"],record["tools"],record["entries"]))
            first = record["engines"]["first"]["node"]
            first["creation"].reverse()
            reject()
            first["creation"].reverse()
            first["samples"]["Slop relaxed"].pop()
            reject()

    def test_units_and_stability(self):
        labels = ("Slop portable","Prior portable","Copy portable")
        runs = {key:dict(zip(labels,[[a],[12],[12]],strict=True)) for key,a in [("x",3),("y",15)]}
        pooled = {name:[r[name][0] for r in runs.values()] for name in labels}
        counts, text = previous("portable",[("frame","engine",pooled,runs)],counts={"frame":3})
        self.assertEqual(counts, ["portable","1","0","0","0","1"])
        self.assertIn("4.000000 | 3.000000 | -25.0% | 1/0/1", text)


if __name__ == "__main__":
    unittest.main()
