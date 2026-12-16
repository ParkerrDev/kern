"""Audit the two map callers and replay their full set of comparisons."""
from collections import Counter
import csv
import json
import unittest

from evaluation.micro import ROOT, digest, images, map_register as study, map_writer, writer_results
from evaluation.micro.test_map_writer import check_native


class ScalarRegister(unittest.TestCase):
    def test_inputs(self):
        self.assertEqual(digest((study.ARCHIVE/"experiment.patch").read_bytes()),
                         "b42288297be614c121ffbf08c636e7ff5c169d1ee3182674828449a19a4aba44")
        data = json.loads((study.ARCHIVE/"programs.json").read_bytes())
        with study.configured():
            writer_results.validate(data)
            table = writer_results.table(data)
        self.assertEqual(table,(study.ARCHIVE/"comparisons.csv").read_text())
        self.assertEqual(data["sha256"],digest((study.ARCHIVE/"samples.xz").read_bytes()))
        meta = data["inputs"]
        prior_data = json.loads((study.map_resolve.ARCHIVE/"programs.json").read_bytes())
        self.assertEqual(meta["cases"],prior_data["inputs"]["cases"])
        for name,pin in meta["modules"].items():
            self.assertEqual(digest((ROOT/name).read_bytes()),pin)
        programs = meta["programs"]
        for mode in images.MODES:
            row = {n:programs[mode+"/"+n] for n in map_writer.NAMES}
            for name,(prior,_) in study.CALLERS.items():
                self.assertEqual(row[name]["bytes"]-row[prior]["bytes"],-8 if name=="Slop" else 0)
            for replacement in (dict(row["Slop"],source="0"*64),row["Prior"]):
                bad = programs | {mode+"/"+n:replacement for n in ("Slop","Check")}
                with self.assertRaises(ValueError):
                    study.check_programs(bad)
            for name in map_writer.NAMES:
                bad = dict(programs)
                bad[mode+"/"+name] = dict(row[name],image="0"*64)
                with self.assertRaises(ValueError):
                    study.check_programs(bad)

    def test_report(self):
        rows = list(csv.DictReader((study.ARCHIVE/"comparisons.csv").read_text().splitlines()))
        self.assertEqual(len(rows),1344)
        report = (ROOT/"map_register.md").read_text().splitlines()
        for category,size in (("Map",98),("Other",14)):
            keys = {k for (m,k),(v,_) in study.cases().items() if m=="process" and
                    (v.operation=="hash_map_lookup")==(category=="Map")}
            self.assertEqual(len(keys),size)
            for caller,(prior,_) in study.CALLERS.items():
                if caller!="Slop":
                    continue
                for peer in (prior,*study.PEERS):
                    group = [r for r in rows if r["peer"]==peer and r["caller"]==caller and r["case"] in keys]
                    self.assertEqual(len(group),2*size)
                    line = [category,"Metal",peer]
                    for mode,field in (("prepared","time"),("process","time"),("process","instructions"),
                                       ("process","peak_kib"),("process","minor_faults")):
                        selected = {r["case"]:r[field] for r in group if r["mode"]==mode}
                        self.assertEqual(selected.keys(),keys)
                        counts = Counter(selected.values())
                        order = ("faster","open","slower") if field=="time" else ("lower","open","higher")
                        self.assertTrue(counts.keys()<=set(order))
                        line.append(" / ".join(str(counts[k]) for k in order))
                    self.assertIn("| "+" | ".join(line)+" |",report)


if __name__=="__main__":
    with study.configured():
        check_native()
