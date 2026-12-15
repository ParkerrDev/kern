"""Verify the scalar probe archive, held-out cases and duplicate controls."""
from collections import Counter
import copy
import csv
import json
from struct import iter_unpack
import unittest

from evaluation.micro import digest, generate, images, map_near, map_quads as study, map_writer
from evaluation.micro import quad_history, writer_results
from evaluation.micro.test_map_writer import check_native


class ScalarProbes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((study.ARCHIVE/"programs.json").read_bytes())

    def test_programs(self):
        with study.configured():
            writer_results.validate(self.data)
        self.assertIs(map_writer.describe,study.original_description)
        self.assertEqual(digest((study.ARCHIVE/"samples.xz").read_bytes()),self.data["sha256"])
        meta = self.data["inputs"]
        for name in ("map_quads.py","map_near.py","map_spans.py"):
            self.assertEqual(meta["modules"][name],digest((study.ROOT/name).read_bytes()))
        for name in study.NAMES:
            altered = copy.deepcopy(meta["programs"])
            altered["prepared/"+name]["image"] = "0"*64
            with self.assertRaises(ValueError):
                study.check_programs(altered)

    def test_chains(self):
        cases = study.cases()
        self.assertEqual(set(cases)-set(map_near.cases()),{(m,k) for k in study.EXTRA for m in images.MODES})
        for k in study.EXTRA:
            case,answer = cases["prepared",k]
            self.assertEqual((case,answer),cases["process",k])
            pairs = iter_unpack("<IIII",case.packet[generate.HEADER.size:])
            homes = Counter(key%131072 for key,_,_,_ in pairs)
            self.assertEqual((sum(homes.values()),max(homes.values())),(65536,int(k)))
            self.assertEqual(len(answer),655361)

    def test_regressions(self):
        report = quad_history.replay(study.ARCHIVE/"regression.xz",self.data["inputs"]["programs"])
        self.assertEqual(set(report["cells"]),{f"{m}/{k}/{n}" for m in images.MODES
                         for k in quad_history.LABELS for n in quad_history.NAMES[1:]})
        lines = (study.ROOT/"map_quads.md").read_text().splitlines()
        for key,verdict in report["verdicts"].items():
            mode,label,peer = key.split("/")
            if peer!="Check":
                values = [f"{r['ratio']:.3f} [{r['low']:.3f}, {r['high']:.3f}]" for r in report["cells"][key]]
                self.assertIn("| "+" | ".join([label,mode,peer,*values,verdict])+" |",lines)
            if verdict!="open":
                self.assertEqual(report["verdicts"][key.rsplit("/",1)[0]+"/Check"],"open")

    def test_controls(self):
        data = copy.deepcopy(self.data)
        data["reports"]["peers"]["verdicts"]["process/63/Check"] = "faster"
        data["instructions"]["values"]["run/63/Check"] = [1]*4
        data["memory"]["values"]["run/63/Check"] = [[1,1,0]]*4
        with study.configured():
            rows = list(csv.DictReader(writer_results.table(data).splitlines()))
        subset = [r for r in rows if r["mode"]=="process" and r["case"]=="63"]
        self.assertEqual(len(subset),6)
        for field in ("time","instructions","peak_kib","minor_faults"):
            self.assertEqual({r[field] for r in subset},{"open"})

    def test_report(self):
        with study.configured():
            table = writer_results.table(self.data)
        self.assertEqual(table,(study.ARCHIVE/"comparisons.csv").read_text())
        report = (study.ROOT/"map_quads.md").read_text().splitlines()
        rows = list(csv.DictReader(table.splitlines()))
        self.assertEqual(len(rows),912)
        for category,size in (("Map",62),("Other",14)):
            labels = {k for (m,k),(v,_) in study.cases().items() if m=="process" and
                      (v.operation=="hash_map_lookup")==(category=="Map")}
            self.assertEqual(len(labels),size)
            for peer in ("Prior",*study.PEERS):
                subset = {(r["mode"],r["case"]):r for r in rows if r["peer"]==peer and r["case"] in labels}
                line = [category,"Slop",peer]
                for field,mode in (("time","prepared"),("time","process"),("instructions","process"),
                                   ("peak_kib","process"),("minor_faults","process")):
                    counts = Counter(subset[mode,k][field] for k in labels)
                    order = ("faster","open","slower") if field=="time" else ("lower","open","higher")
                    self.assertTrue(counts.keys()<=set(order))
                    line.append(" / ".join(str(counts[k]) for k in order))
                self.assertIn("| "+" | ".join(line)+" |",report)


if __name__=="__main__":
    with study.configured():
        check_native()
