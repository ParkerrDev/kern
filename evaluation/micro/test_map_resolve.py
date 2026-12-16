"""Audit the two map callers and replay their common shortlist of cases."""
from collections import Counter
import csv
import json
import lzma
from struct import iter_unpack
import unittest

from evaluation.micro import ROOT, digest, images, map_resolve as study, map_writer, resolve_history, writer_results
from evaluation.micro.test_map_writer import check_native


class ScalarResolve(unittest.TestCase):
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
                self.assertEqual(row[name]["bytes"]-row[prior]["bytes"],32 if name=="Slop" else 0)
            for name in map_writer.NAMES:
                bad = dict(programs)
                bad[mode+"/"+name] = dict(row[name],image="0"*64)
                with self.assertRaises(ValueError):
                    study.check_programs(bad)

    def test_new_cases(self):
        cap = 131072
        for width,label in enumerate(study.EXTRA,2):
            pair = study.cases()["prepared",label]
            self.assertEqual(pair,study.cases()["process",label])
            case,answer = pair
            rows = list(iter_unpack("<IIII",case.packet[-65535*16:]))
            values = {k:v for k,v,_,_ in rows}
            self.assertEqual(set(values),{cap*i+128*j+13 for i in range(width) for j in range(1024)})
            self.assertEqual(answer[0],0)
            self.assertEqual(list(iter_unpack("<BI",answer[1:])),
                             [(q in values,values.get(q,0)) for _,_,a,b in rows for q in (a,b)])

    def test_regressions(self):
        report = json.loads((study.ARCHIVE/"programs.json").read_bytes())
        data = json.loads(lzma.decompress((study.ARCHIVE/"regression.xz").read_bytes()))
        self.assertEqual(data["inputs"],resolve_history.inputs(report["inputs"]["programs"]))
        self.assertEqual(len(data["rows"]),2)
        self.assertEqual(len(data["observations"]),2)
        for rows,host in zip(data["rows"],data["observations"],strict=True):
            self.assertEqual(digest(map_writer.canonical(rows)),host["samples"])
        for mode in images.MODES:
            for key in resolve_history.LABELS:
                prefix = mode+"/"+key+"/"
                for peer in ("Prior","Earlier","Check"):
                    cells = data["report"]["cells"][prefix+peer]
                    self.assertEqual(len(cells),2)
                    if peer=="Check":
                        self.assertEqual(map_writer.two_fields.verdict(cells),"open")

    def test_report(self):
        rows = list(csv.DictReader((study.ARCHIVE/"comparisons.csv").read_text().splitlines()))
        self.assertEqual(len(rows),1344)
        report = (ROOT/"map_resolve.md").read_text().splitlines()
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
