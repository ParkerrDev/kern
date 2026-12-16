"""Audit the two map callers and replay their common shortlist of cases."""
from collections import Counter
import csv
import json
from struct import iter_unpack
import unittest

from evaluation.micro import ROOT, digest, generate, images, map_tag_pair as study, map_writer, writer_results
from evaluation.micro.test_map_writer import check_native


class TaggedPair(unittest.TestCase):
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
                self.assertEqual(row[name]["bytes"]-row[prior]["bytes"],0 if name=="Slop" else -8)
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
                for _ in range(20):
                    if slots.setdefault(pos,k)==k:
                        break
                    pos = (pos+1)%cap
                else:
                    self.fail("unexpected chain")
                values[k] = v
            tag = {"pair-inside":3,"pair-wrap":2,"pair-vacant":0,"pair-retry":4}[label]
            self.assertEqual(slots[tag],0)
            self.assertTrue(zero)
            home = (tag-3)%cap
            self.assertIn(home,slots)
            self.assertIn((home+1)%cap,slots)
            if label=="pair-vacant":
                self.assertNotIn((home+2)%cap,slots)
                self.assertEqual(slots[tag+1],1)
                self.assertTrue(all(b not in values for _,_,_,b in rows))
            elif label=="pair-retry":
                self.assertTrue(all(j in slots for j in range(17)))
                self.assertTrue(all(b not in values for _,_,_,b in rows[1::2]))
            else:
                self.assertIn((home+2)%cap,slots)
                self.assertEqual(slots[tag+1]%cap,home)
                self.assertNotIn(tag+2,slots)
                self.assertIn(slots[tag+1],{b for _,_,_,b in rows})
            replies = list(iter_unpack("<BI",answer[1:]))
            self.assertEqual(replies,[(q in values,values.get(q,0)) for _,_,a,b in rows for q in (a,b)])

    def test_report(self):
        rows = list(csv.DictReader((study.ARCHIVE/"comparisons.csv").read_text().splitlines()))
        self.assertEqual(len(rows),1200)
        report = (ROOT/"map_tag_pair.md").read_text().splitlines()
        for category,size in (("Map",86),("Other",14)):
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
