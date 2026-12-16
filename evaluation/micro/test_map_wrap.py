"""Audit the two map callers and replay their common shortlist of cases."""
from collections import Counter
import csv
import json
from struct import iter_unpack
import unittest

from evaluation.micro import ROOT, digest, generate, images, map_wrap as study, map_writer, writer_results
from evaluation.micro.test_map_writer import check_native


class WrappedMaps(unittest.TestCase):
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
                self.assertEqual(row[name]["bytes"]-row[prior]["bytes"],20 if name=="Slop" else 60)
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
            slots,values = {},{}
            zero = set()
            for k,v,_,_ in rows:
                if k==0:
                    zero.add(v)
                pos = k%cap
                for _ in range(12):
                    if slots.setdefault(pos,k)==k:
                        break
                    pos = (pos+1)%cap
                else:
                    self.fail("unexpected chain")
                values[k] = v
            self.assertEqual(zero,{0})
            self.assertEqual([slots[i] for i in (cap-2,cap-1,0)],[cap-2,cap-1,0])
            self.assertTrue(any(k%cap!=i for i,k in slots.items()))
            third = 2*cap-2
            self.assertEqual(slots.get(1),None if label=="third-empty" else third)
            retry = label in ("third-retry","third-last")
            self.assertEqual(slots.get(2),third+cap if retry else None)
            self.assertEqual([b for _,_,_,b in rows],
                             [third+cap if label=="third-retry" else third]*65534+
                             [third+cap if retry else third])
            replies = list(iter_unpack("<BI",answer[1:]))
            self.assertEqual(replies,[(q in values,values.get(q,0)) for _,_,a,b in rows for q in (a,b)])

    def test_report(self):
        rows = list(csv.DictReader((study.ARCHIVE/"comparisons.csv").read_text().splitlines()))
        self.assertEqual(len(rows),2016)
        report = (ROOT/"map_wrap.md").read_text().splitlines()
        for category,size in (("Map",70),("Other",14)):
            keys = {k for (m,k),(v,_) in study.cases().items() if m=="process" and
                    (v.operation=="hash_map_lookup")==(category=="Map")}
            self.assertEqual(len(keys),size)
            for caller,(prior,_) in study.CALLERS.items():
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
