"""Verify order, offsets, executable identity and every repeated comparison."""
from copy import deepcopy
import csv
import unittest

from evaluation.micro import lex_batch as batch


class ComparisonBatches(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record,cls.table = batch.replay()
        cls.pins = cls.record["build"]

    def test_previous(self):
        previous,table = batch.replay(revision="lex")
        self.assertEqual(batch.digest((batch.ROOT/"history/lex-batch.json").read_bytes()),
                         "cc4aba1ad12dcc8bed6f835f56ecb6ee93e4156a5b9fda74e907d8b5c67dd079")
        self.assertEqual(table["raw_sha256"],
                         "93c53c50c474bd62140654d07bdfa6846332658cf8258716b74f374c3db3ed0a")
        helpers = previous["build"]["helpers"]
        self.assertEqual(helpers["Previous"]["size"],244)
        self.assertEqual(helpers["Kern"]["size"],913)
        self.assertEqual(helpers["Kern"],self.pins["helpers"]["Previous"])
        self.assertEqual(previous["plan"]["cases"],self.record["plan"]["cases"])
        with (batch.BENCH/"lex-batch-results.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        remaining = dict(table["cells"])
        for row in rows:
            key = "/".join(row[k] for k in ("input_bytes","first_difference","baseline"))
            cell = remaining.pop(key)
            expected = [cell["baseline"]["median"],cell["candidate"]["median"],
                        cell["ratio"],*cell["simultaneous95"]]
            self.assertEqual([float(row[k]) for k in ("baseline_median_ns","kern_median_ns",
                "geometric_ratio","simultaneous95_low","simultaneous95_high")],expected)
            calls = previous["plan"]["cases"][key.rsplit("/",1)[0]]["calls"]
            self.assertEqual((int(row["calls_per_batch"]),row["paired_blocks"],row["scored"]),
                             (calls,"30","False"))
        self.assertFalse(remaining)
        for old,new in zip(previous["rows"],self.record["rows"],strict=True):
            self.assertEqual(old[:5],new[:5])
            self.assertEqual([(r[0],*r[2:]) for r in old[5]],[(r[0],*r[2:]) for r in new[5]])

    def test_identities(self):
        self.assertEqual(batch.digest(batch.PINS.read_bytes()),
                         "909bf3173786976b07eb9158f44d084803f78fe7d9baa4e6f8b4b23192f08e9d")
        self.assertEqual(self.table["raw_sha256"],
                         "5ca23a76851889914f1ba7cb0456f43776aa7f59f97f4a1362fb45081d00e2fc")
        for name in ("Kern","Previous"):
            record = deepcopy(self.record)
            record["build"]["helpers"][name]["elf"] = "0"*64
            with self.assertRaisesRegex(ValueError,"unrecognized comparison image"):
                batch.validate(record,record["build"])
        self.assertEqual(self.pins["helpers"]["Kern"]["size"],1191)
        self.assertEqual(self.pins["helpers"]["Previous"]["size"],913)

    def test_shapes(self):
        self.assertEqual(len(self.record["rows"]),1188)
        self.assertEqual(self.table["family_size"],72)
        self.assertIs(self.table["scored"],False)
        self.assertNotIn("aggregate",self.table)
        for n,pos in batch.CASES:
            a,b,calls,expected = batch.fixture(n,pos)
            self.assertEqual((len(a),len(b)),(n,n))
            index = {"early":3,"middle":n//2,"last":n-1,"equal":n}[pos]
            differences = [i for i,(x,y) in enumerate(zip(a,b,strict=True)) if x!=y]
            self.assertEqual(differences,list(range(index,min(index+2,n))))
            self.assertEqual(expected,0 if index==n else (1 if a[index]>b[index] else -1))
            if len(differences)==2:
                self.assertEqual(a[index+1]-b[index+1],-255*expected)
            self.assertEqual(calls,min(262144,33554432//(index+1)))
            for name in ("Previous","libc"):
                cell = self.table["cells"][f"{n}/{pos}/{name}"]
                self.assertEqual((cell["candidate"]["n"],cell["baseline"]["n"]),(30,30))
            results = [r[5][0][3] for r in self.record["rows"] if r[0]>=0 and r[1:3]==[n,pos]]
            self.assertEqual(results,[expected,-expected]*15)

    def test_reject_substitutions(self):
        record = deepcopy(self.record)
        rows = record["rows"]
        warm = rows[0]
        for obj,key,value in (
            (record,"rows",rows[1:]), (record,"rows",rows+[rows[-1]]),
            (warm,3,warm[3]+1), (warm,4,warm[4]+1), (rows[-1],5,rows[-1][5][::-1]),
            (warm[5][0],1,True),(warm[5][1],2,0),(warm[5][2],3,2),
            (rows[-1][5][0],1,0),(record["host"],"machine","aarch64"),
            (record["plan"],"scored",True),(record["plan"]["cases"]["256/last"],"calls",0),
            (record["build"],"harness","0"*64),(record["build"],"libc","0"*64)):
            with self.subTest(field=key):
                before,obj[key] = obj[key],value
                with self.assertRaises(ValueError):
                    batch.validate(record,self.pins)
                obj[key] = before
