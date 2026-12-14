"""Check the local four-field schedules, archived inputs and interval decisions."""
from collections import Counter
import csv
from itertools import permutations
import json
from pathlib import Path
import unittest

from evaluation.micro import digest, field_batches, field_checks, field_replay, four_fields
from evaluation.micro import prefix_batches, private_replay, two_fields
from evaluation.micro.test_private_cache import direction


class FourFields(unittest.TestCase):
    def test_programs(self):
        folder = field_replay.PUBLISHED
        report = json.loads((folder/field_replay.REPORT).read_bytes())
        cases = four_fields.programs()
        self.assertEqual(len(cases),32)
        self.assertEqual(report["inputs"]["study"],digest(Path(four_fields.__file__).read_bytes()))
        self.assertEqual(report["inputs"]["cases"],{k:[digest(v.packet),digest(a)]
                                                    for (_,k),(v,a) in cases.items()})
        self.assertEqual(set(report["measurements"]),{f"{m}/{k}/{p}" for m,k in cases
                                                      for p in two_fields.NAMES[1:]})
        self.assertEqual(tuple(r["seed"] for r in report["observations"]),four_fields.SEEDS)
        for key,rows in report["measurements"].items():
            self.assertEqual(len(rows),2)
            self.assertEqual(report["verdicts"][key],two_fields.verdict(rows))
        controls = list(field_checks.fixtures())
        self.assertEqual(len(controls),128)
        self.assertEqual(len({(int.from_bytes(r[1:],"little",signed=True)//302)
                              for _,r in controls[:27]}),27)

    def test_probe(self):
        folder = field_replay.PUBLISHED
        manifest = json.loads((folder/private_replay.MANIFEST).read_bytes())
        self.assertEqual(manifest["sha256"],digest((folder/private_replay.DATA).read_bytes()))
        self.assertEqual(set(manifest["helpers"]),{k for p in field_batches.SEEDS
                                                   for _,_,k in private_replay.records(p)})
        for receipt in manifest["helpers"].values():
            self.assertEqual(receipt["runner"],digest(Path(field_batches.__file__).read_bytes()))
            self.assertEqual(receipt["timer"],digest(Path(prefix_batches.__file__).read_bytes()))
            self.assertEqual(receipt["libc"],next(iter(manifest["helpers"].values()))["libc"])

    def test_grid(self):
        for profile in field_batches.SEEDS:
            grid = field_batches.grid(profile)
            for key,(_,_,mode,n) in grid.items():
                label = key.split("/")[0]
                self.assertLessEqual(len(label),4)
                self.assertLessEqual(label.count("s"),1)
                if profile=="once":
                    self.assertEqual(n,len(label) if mode==10 else 1)
                else:
                    self.assertTrue(4<=n<=12)
            plan = field_batches.schedule(profile,"original",1)
            orders = Counter(row[7:] for block,key,row in plan if block>=0 and key=="ccsc/4096/128")
            self.assertEqual(orders,Counter({o:10 for o in permutations(range(3))}))
            with (field_replay.PUBLISHED/(profile+".csv")).open() as source:
                rows = list(csv.DictReader(source))
            self.assertEqual(len(rows),len(grid))
            self.assertEqual(set(grid),{"/".join(r[k] for k in ("batch","bytes","first")) for r in rows})
            for r in rows:
                for peer in ("prior","libc"):
                    expected = direction(r,peer) if direction(r,"identical")=="open" else "open"
                    self.assertEqual(expected,r[peer],(profile,r))
