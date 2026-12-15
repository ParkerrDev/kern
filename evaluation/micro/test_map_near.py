"""Check probe workloads, controls and reported counts independently of timing."""
from collections import Counter
import copy
import csv
import json
from pathlib import Path
from struct import iter_unpack
import unittest

from evaluation.micro import digest, generate, images, map_near as near, map_writer as writer, writer_results as results
from evaluation.micro.test_map_writer import check_native


class ProbeStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((near.ARCHIVE/"programs.json").read_bytes())

    def test_inventory(self):
        with near.configured():
            results.validate(self.data)
        self.assertEqual(digest((near.ARCHIVE/"samples.xz").read_bytes()),self.data["sha256"])
        meta = self.data["inputs"]
        self.assertEqual(meta["modules"]["map_near.py"],digest(Path(near.__file__).read_bytes()))
        for name in ("Prior","Earlier","Twin","Check",*near.PEERS):
            programs = copy.deepcopy(meta["programs"])
            programs["process/"+name]["image"] = "0"*64
            with self.assertRaises(ValueError):
                near.check_programs(programs)
        self.assertIs(writer.cases,near.original_cases)
        self.assertIs(writer.describe,near.original_description)

    def test_queries(self):
        cases = near.cases()
        self.assertEqual(set(cases)-set(writer.cases()),{(m,k) for m in images.MODES for k in near.EXTRA})
        for key in near.EXTRA:
            case,answer = cases["process",key]
            self.assertEqual(cases["prepared",key],(case,answer))
            rows = list(iter_unpack("<IIII",case.packet[generate.HEADER.size+3:]))
            self.assertEqual(len(rows),65535)
            self.assertEqual(len(answer),655351)
            if key.startswith("edge"):
                width = 4 if key=="edge-four" else 5
                self.assertEqual({k%131072 for k,_,_,_ in rows},{131072-width})
                self.assertEqual(len({k for k,_,_,_ in rows}),width+2)
            else:
                self.assertEqual([r[0] for r in rows[:3]],[131072,0,262144])
                self.assertTrue(all(v==0 for k,v,_,_ in rows if k==0))
                exceptions = [i for i,(_,_,a,b) in enumerate(rows) if (a,b)!=(0,131072)]
                if key=="tag-mix":
                    self.assertGreater(len(exceptions),60000)
                else:
                    self.assertEqual(exceptions,[32767] if key=="tag-break" else [])

    def test_table(self):
        with near.configured():
            table = results.table(self.data)
        self.assertEqual(table,(near.ARCHIVE/"comparisons.csv").read_text())
        report = (near.ROOT/"map_near.md").read_text().splitlines()
        rows = list(csv.DictReader(table.splitlines()))
        self.assertEqual(len(rows),1632)
        for category,size in (("Map",54),("Other",14)):
            keys = {k for (m,k),(v,_) in near.cases().items() if m=="process" and
                    (v.operation=="hash_map_lookup")==(category=="Map")}
            self.assertEqual(len(keys),size)
            for caller,(prior,_) in near.CALLERS.items():
                for peer in (prior,*near.PEERS):
                    subset = {(r["mode"],r["case"]):r for r in rows if r["caller"]==caller
                              and r["peer"]==peer and r["case"] in keys}
                    line = [category,caller,peer]
                    for field,mode in (("time","prepared"),("time","process"),("instructions","process"),
                                       ("peak_kib","process"),("minor_faults","process")):
                        counts = Counter(subset[mode,k][field] for k in keys)
                        order = ("faster","open","slower") if field=="time" else ("lower","open","higher")
                        self.assertTrue(counts.keys()<=set(order))
                        line.append(" / ".join(str(counts[k]) for k in order))
                    self.assertIn("| "+" | ".join(line)+" |",report)


if __name__=="__main__":
    with near.configured():
        check_native()
