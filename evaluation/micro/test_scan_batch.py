"""Replay the scan experiment and reject substitutions even in the warmups."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from evaluation.micro import scan_batch as batch


class ScanBatches(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record, cls.table = batch.replay()
        cls.pins = cls.record["build"]

    def test_archive(self):
        old,table = batch.replay(revision="seek")
        self.assertEqual(batch.digest((batch.ROOT/"history/seek-batch.json").read_bytes()),
                         "124b78e6ff8ecf6330ddb783cf30f596ab5b6fc1e38c32da9f9b3ed736e0198e")
        self.assertEqual(table["raw_sha256"],
                         "e541bc1b8659763512ba30163ab2bef3f9cc857492623b0086d735a86288e922")
        self.assertEqual(batch.digest(batch.PINS.read_bytes()),
                         "713922a1ec10e1edbdd89e0a271a3850787f46a793ca9862760c12f38b5e7bc3")
        self.assertEqual(self.table["raw_sha256"],
                         "6b4d37b6706e13734826ad063ff77efa5f608967218bb511ce9fea8a01a95b0c")
        for name in ("blocks","seed","warmups","cases","flags","programs"):
            self.assertEqual(old["plan"][name],self.record["plan"][name])
        for name in ("tools","libc"):
            self.assertEqual(old["build"][name],self.pins[name])
        for name in ("sha256","size"):
            self.assertEqual(old["build"]["helpers"]["Kern"][name],self.pins["helpers"]["Previous"][name])
        with self.assertRaises(ValueError):
            batch.validate(old,old["build"])
        self.assertEqual(len(self.record["rows"]),396)
        self.assertIs(self.table["scored"],False)
        self.assertNotIn("aggregate",self.table)
        self.assertEqual(self.table["family_size"],24)
        for n in batch.LENGTHS:
            for pos,index in (("early",3),("last",n-1),("absent",n)):
                data,key,calls,expected = batch.fixture(n,pos)
                self.assertEqual((len(data),expected),(n,index))
                self.assertEqual(data.count(key),int(index<n))
                self.assertEqual(calls,262144 if pos=="early" else 16777216//n)
                for peer in ("Previous","libc"):
                    cell = self.table["cells"][f"{n}/{pos}/{peer}"]
                    self.assertEqual((cell["candidate"]["n"],cell["baseline"]["n"]),(30,30))

    def test_wrong_images(self):
        for label in batch.PROGRAMS[:2]:
            record = deepcopy(self.record)
            record["build"]["helpers"][label]["elf"] = "0"*64
            with self.assertRaisesRegex(ValueError,"unrecognized scan image"):
                batch.validate(record,record["build"])
        for field in ("harness","libc"):
            record = deepcopy(self.record)
            record["build"][field] = "0"*64
            with self.assertRaisesRegex(ValueError,"different scan binaries"):
                batch.validate(record,self.pins)

    def test_complete_schedule(self):
        for edit in ("drop","extra","offset","order","calls","time","index","fixture","host"):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                record = deepcopy(self.record)
                rows = record["rows"]
                if edit=="drop":
                    rows.pop()
                elif edit=="extra":
                    rows.append(rows[-1])
                elif edit=="offset":
                    rows[0][3] += 1
                elif edit=="order":
                    rows[-1][4].reverse()
                elif edit=="calls":
                    rows[0][4][1][2] -= 1
                elif edit=="time":
                    rows[-1][4][0][1] = True
                elif edit=="index":
                    rows[0][4][0][3] += 1
                elif edit=="fixture":
                    record["plan"]["cases"]["4096/last"]["hash"] = "0"*64
                else:
                    record["host"]["machine"] = "aarch64"
                batch.validate(record,self.pins)

    def test_published_times(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            for source in (batch.PINS,batch.BENCH/batch.RAW):
                (path/source.name).write_bytes(source.read_bytes())
            table = deepcopy(self.table)
            table["cells"]["4096/last/libc"]["candidate"]["median"] += 1
            (path/batch.SUMMARY).write_bytes(batch.canonical(table))
            with self.assertRaisesRegex(ValueError,"bad scan estimates"):
                batch.replay(path)
