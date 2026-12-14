"""Check search fixtures, duplicate controls and published observations."""
from collections import Counter
import csv
import json
from pathlib import Path
import unittest

from evaluation.micro import digest, prefix_batches as batches, single_search as study
from evaluation.micro.oracle import HEADER

HERE = Path(__file__).parent


class SingleSearch(unittest.TestCase):
    def test_inputs(self):
        cases = study.programs()
        self.assertEqual(len(cases),54)
        controls = study.controls()
        self.assertEqual(len(controls),24)
        self.assertEqual(Counter(k.split("-")[0] for m,k in controls),
                         {"inside":8,"miss":8,"early":4,"large":4})
        for (_,label),(v,reply) in {**cases,**controls}.items():
            _,off,n,size,right,key = HEADER.unpack_from(v.packet)
            self.assertEqual((size,right),(len(v.packet)-HEADER.size,0))
            data = v.packet[HEADER.size+off:HEADER.size+off+n]
            index = next((i for i,c in enumerate(data) if c==key),n)
            self.assertEqual(index,int(label.split("-")[-1]))
            self.assertEqual(reply,bytes([0])+index.to_bytes(8,"little"))
        self.assertTrue(set(study.SEEDS).isdisjoint(study.CONTROL_SEEDS))

    def test_duplicate_gate(self):
        verdicts = {"k/Prior":"faster","k/Base":"faster","k/Same":"open","k/Twin":"open"}
        self.assertEqual(study.decision(verdicts,"k"),"faster")
        for name in verdicts:
            self.assertEqual(study.decision({**verdicts,name:"slower"},"k"),"open")

    def test_published_verdicts(self):
        primary,controls = [json.loads((HERE/f"single_{name}.json").read_bytes())
                            for name in ("search","controls")]
        self.assertEqual(primary["inputs"]["programs"],controls["inputs"]["programs"])
        self.assertEqual(controls["inputs"]["copies"],study.COPIES)
        for r,grid,names in ((primary,study.programs(),study.trials.NAMES),
                             (controls,study.controls(),tuple(study.COPIES))):
            self.assertEqual(r["inputs"]["cases"],{k:[digest(v.packet),digest(a)] for (_,k),(v,a) in grid.items()})
            keys = {f"{m}/{k}/{p}" for m,k in grid for p in names[1:]}
            self.assertEqual(set(r["measurements"]),keys)
            self.assertTrue(all(len(v)==2 for v in r["measurements"].values()))
            self.assertEqual(r["verdicts"],{k:study.trials.verdict(v) for k,v in r["measurements"].items()})
        self.assertEqual(controls["outcomes"],{k:study.decision(controls["verdicts"],m+"/"+k)
                                                for m,k in study.controls()})

    def test_single_batches(self):
        grid = batches.single_grid()
        self.assertEqual(len(grid),705)
        for n,p,mode,reps in grid.values():
            self.assertIn(mode,(0,8,11,12,13))
            self.assertEqual(reps,1)
            self.assertTrue(0<=p<=n)
        with (HERE/"single_batches.csv").open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows),len(grid))
        self.assertEqual(set(grid),{"/".join(r[k] for k in ("batch","bytes","first")) for r in rows})
        self.assertIn("scan/131072/131072",grid)
        self.assertIn("scan/131073/131073",grid)
