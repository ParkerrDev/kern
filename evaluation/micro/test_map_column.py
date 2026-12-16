"""Audit the two map callers and replay their common shortlist of cases."""
from collections import Counter
import csv
import json
from struct import iter_unpack
import unittest

from evaluation.micro import ROOT, digest, generate, images, map_column as study, map_writer, writer_results
from evaluation.micro.test_map_writer import check_native


class RepeatedColumn(unittest.TestCase):
    def test_inputs(self):
        data = json.loads((study.ARCHIVE/"programs.json").read_bytes())
        with study.configured():
            writer_results.validate(data)
            table = writer_results.table(data)
        self.assertEqual(table,(study.ARCHIVE/"comparisons.csv").read_text())
        self.assertEqual(data["sha256"],digest((study.ARCHIVE/"samples.xz").read_bytes()))
        meta = data["inputs"]
        for name,pin in meta["modules"].items():
            self.assertEqual(digest((ROOT/name).read_bytes()),pin)
        programs = meta["programs"]
        for mode in images.MODES:
            row = {n:programs[mode+"/"+n] for n in map_writer.NAMES}
            for name,(prior,_) in study.CALLERS.items():
                self.assertEqual(row[name]["bytes"]-row[prior]["bytes"],0 if name=="Slop" else 216)
            for name in map_writer.NAMES:
                bad = dict(programs)
                bad[mode+"/"+name] = dict(row[name],image="0"*64)
                with self.assertRaises(ValueError):
                    study.check_programs(bad)

    def test_new_cases(self):
        cap = 131072
        for label in study.EXTRA:
            pair = study.cases()["prepared",label]
            self.assertEqual(pair,study.cases()["process",label])
            case,answer = pair
            rows = list(iter_unpack("<IIII",case.packet[generate.HEADER.size+3:]))
            self.assertEqual(len(rows),65535)
            values = {k:v for k,v,_,_ in rows}
            self.assertEqual(set(values),{i*cap for i in range(7)})
            pairs = [(a,b) for _,_,a,b in rows]
            self.assertEqual(pairs[0][1],pairs[1][1])
            if label=="repeat-hole":
                self.assertEqual(set(pairs),{(cap,17)})
            elif label=="repeat-switch":
                self.assertEqual(set(pairs[:16384]),{(cap,3*cap)})
                self.assertEqual({a for a,_ in pairs[16384:49152]},{0,cap,2*cap})
                self.assertEqual({b for _,b in pairs[:49152]},{3*cap})
                self.assertEqual(len({b for _,b in pairs[49152:]}),4)
            elif label=="repeat-change":
                self.assertEqual(pairs[:2],[(cap,17)]*2)
                self.assertTrue(all(a in values and b in values for a,b in pairs[2:]))
            else:
                self.assertEqual([(i,a) for i,(a,_) in enumerate(pairs) if a>3*cap],[(32767,6*cap)])
                self.assertEqual({b for _,b in pairs},{0})
            replies = list(iter_unpack("<BI",answer[1:]))
            self.assertEqual(replies,[(q in values,values.get(q,0)) for _,_,a,b in rows for q in (a,b)])

    def test_report(self):
        rows = list(csv.DictReader((study.ARCHIVE/"comparisons.csv").read_text().splitlines()))
        self.assertEqual(len(rows),1248)
        report = (ROOT/"map_column.md").read_text().splitlines()
        for category,size in (("Map",90),("Other",14)):
            keys = {k for (m,k),(v,_) in study.cases().items() if m=="process" and
                    (v.operation=="hash_map_lookup")==(category=="Map")}
            self.assertEqual(len(keys),size)
            for caller,(prior,_) in study.CALLERS.items():
                if caller!="Batch":
                    continue
                for peer in (prior,*study.PEERS):
                    group = [r for r in rows if r["peer"]==peer and r["caller"]==caller and r["case"] in keys]
                    self.assertEqual(len(group),2*size)
                    line = [category,caller,peer]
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
