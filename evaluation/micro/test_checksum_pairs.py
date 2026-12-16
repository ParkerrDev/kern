"""Independent checks for the x86-64 checksum experiment."""
from collections import Counter
from copy import deepcopy
from itertools import permutations
import json
import math
from pathlib import Path
import unittest

from evaluation.micro import checksum_pairs as study, checksum_pair_results as results, checksum_results as analysis, canonical, digest


class Checksum(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(study.REPORT.read_bytes())
        cls.results = results.replay(cls.data)

    def test_report(self):
        report = Path(__file__).with_name("checksum_pairs.md").read_text()
        self.assertIn(results.table(self.results),report)
        self.assertEqual(len(self.results),14)
        for value in self.results.values():
            self.assertEqual(value["instructions"],"lower")
            self.assertEqual(value["time"],"open")
            self.assertEqual(analysis.direction(value["copies"]),"open")

    def test_raw_times(self):
        for i,run in enumerate(self.data["runs"][:2]):
            groups = {key:[] for key in self.results}
            for block,key,items in run["rows"]:
                if block>=0:
                    groups[key].append(items)
            for key,rows in groups.items():
                order = Counter(tuple(n for n,_ in row) for row in rows)
                self.assertEqual(order,{p:10 for p in permutations(study.NAMES)})
                for peer,kind in (("Prior","timings"),("Copy","copies")):
                    logs = [math.log(dict(row)["Slop"]/dict(row)[peer]) for row in rows]
                    self.assertAlmostEqual(math.exp(sum(logs)/len(logs)),
                                           self.results[key][kind][i]["ratio"],places=12)

    def test_counts(self):
        for key,value in self.results.items():
            case = key.split("/")[1]
            size = self.data["inputs"]["cases"][case]["programs"]["Slop"]["bytes"]
            expected = study.delta(size-4)
            # Whole-task perf readings also include the I/O runtime.
            # Verify the exact startup delta there with the emulator.
            if key in ("run/batch","run/scalar"):
                continue
            prior,slop = (value["spans"][k] for k in ("Prior","Slop"))
            self.assertLessEqual(prior[0]-slop[1],expected)
            self.assertGreaterEqual(prior[1]-slop[0],expected)

    def test_controls(self):
        run = deepcopy(self.data["runs"][-1])
        keys = sorted(self.results)
        for _,_,values in run["rows"][:4]:
            for row in values:
                if row[0]=="Copy":
                    row[2] = 1
        self.assertEqual(analysis.counters(keys,run)[keys[0]]["instructions"],"open")
        with self.assertRaises(ValueError):
            analysis.counters(keys,dict(run,rows=run["rows"][1:]))

    def test_changed_measurements(self):
        raw = deepcopy(self.data)
        run = raw["runs"][0]
        run["rows"][0][2].reverse()
        with self.assertRaises(ValueError):
            results.validate(raw)
        run["host"]["samples"] = digest(canonical(run["rows"]))
        with self.assertRaises(ValueError):
            analysis.schedule(results.validate(raw),run)

    def test_boundaries(self):
        for length in range(4097):
            words,small = divmod(length,8)
            pairs,tail = divmod(length,16)
            self.assertEqual(study.delta(length),1+3*words+3*small-4*pairs-3*tail)
        self.assertEqual([study.delta(n) for n in (8,159,168,176)],[-20,-2,0,23])

    def test_program_pair(self):
        old = b"a"+study.PRIOR+b"b1234"
        new = b"a"+study.PAIRS+b"b5678"
        self.assertEqual(study.compare(old,new),1)
        for damaged in (b"z"+new[1:],new[:-5]+b"x5678",new+new):
            with self.assertRaises(ValueError):
                study.compare(old,damaged)
