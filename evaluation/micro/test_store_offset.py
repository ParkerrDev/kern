"""Check the complete program lineage, controls and published store results."""

from collections import Counter
import csv
import json
import unittest

from evaluation.micro import ROOT, digest, high_math, store_offset as study, writer_results


class StoreOffset(unittest.TestCase):
    def test_archive(self):
        data = json.loads((study.ARCHIVE/"programs.json").read_bytes())
        with study.configured():
            writer_results.validate(data)
            table = writer_results.table(data)
        self.assertEqual(table,(study.ARCHIVE/"comparisons.csv").read_text())
        self.assertEqual(data["sha256"],digest((study.ARCHIVE/"samples.xz").read_bytes()))
        self.assertEqual(data["inputs"]["modules"],{k:digest((ROOT/k).read_bytes()) for k in study.MODULES})
        for mode in ("prepared/","process/"):
            programs = data["inputs"]["programs"]
            self.assertEqual(programs[mode+"Prior"]["bytes"]-programs[mode+"Slop"]["bytes"],20)
            for name in study.NAMES:
                bad = dict(programs)
                key = mode+name
                bad[key] = dict(bad[key],image="0"*64)
                with study.settings(), self.assertRaises(ValueError):
                    high_math.check_programs(bad)

    def test_results(self):
        rows = list(csv.DictReader((study.ARCHIVE/"comparisons.csv").read_text().splitlines()))
        self.assertEqual(len(rows),912)
        report = (ROOT/"store_offset.md").read_text().splitlines()
        for category,size in (("Map",62),("Other",14)):
            keys = {k for (m,k),(v,_) in study.cases().items() if m=="process" and
                    (v.operation=="hash_map_lookup")==(category=="Map")}
            self.assertEqual(len(keys),size)
            for peer in ("Prior",*study.PEERS):
                group = [r for r in rows if r["peer"]==peer and r["case"] in keys]
                self.assertEqual(len(group),2*size)
                line = [category,"Slop",peer]
                for mode,field in (("prepared","time"),("process","time"),("process","instructions"),
                                   ("process","peak_kib"),("process","minor_faults")):
                    selected = {r["case"]:r[field] for r in group if r["mode"]==mode}
                    self.assertEqual(selected.keys(),keys)
                    counts = Counter(selected.values())
                    order = ("faster","open","slower") if field=="time" else ("lower","open","higher")
                    self.assertTrue(counts.keys()<=set(order))
                    line.append(" / ".join(str(counts[k]) for k in order))
                self.assertIn("| "+" | ".join(line)+" |",report)
