"""Check reference bytes, peer identity, schedule order and sample units."""
import json
from pathlib import Path
import tempfile
import unittest

from broadcast_report import ARCHIVE, controls, initial_table, tables
from tiles_report import ARCHIVE as PROBE, identities


class RowBroadcast(unittest.TestCase):
    def test_builds(self):
        record = json.loads((ARCHIVE / "short.json").read_text())
        hashes, entries = record["sha256"], record["entries"]
        controls(hashes, entries)
        for name in hashes:
            with self.subTest(name=name), self.assertRaises(ValueError):
                controls({**hashes,name:"0"*64},entries)
        with self.assertRaises(ValueError):
            controls(hashes,{**entries,"Rust portable":"frame"})
        prior = hashes["Prior relaxed"]
        with self.assertRaises(ValueError):
            controls({**hashes,"Slop relaxed":prior,"Copy relaxed":prior},entries)

    def test_initial_sources(self):
        record = json.loads((ARCHIVE / "short.json").read_text())
        initial_table(record)
        record["sources"]["bench/web/broadcast.py"] = "0"*64
        with self.assertRaisesRegex(ValueError,"Changed wide sources"):
            initial_table(record)

    def test_probe(self):
        hashes = json.loads((PROBE / "short.json").read_text())["sha256"]
        identities(hashes)
        for name in ("Prior","Copy","Scalar","Scalar copy"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                identities({**hashes,name:"0"*64})
        with self.assertRaises(ValueError):
            identities({**hashes,"Clamp":hashes["Scalar"]})

    def test_checks(self):
        def reject():
            with tempfile.TemporaryDirectory(dir="build") as folder:
                (Path(folder) / "short.json").write_text(json.dumps(record))
                with self.assertRaisesRegex(ValueError,"Invalid observations"):
                    list(tables(Path(folder),record["sha256"],record["sources"],record["tools"],record["entries"]))

        record = json.loads((ARCHIVE / "short.json").read_text())
        node = record["engines"]["last"]["node"]
        node["passes"] -= 1
        reject()
        node["passes"] += 1
        node["order"][0].reverse()
        reject()
        node["order"][0].reverse()
        node["samples"]["Hoisted portable"].pop()
        reject()


if __name__ == "__main__":
    unittest.main()
