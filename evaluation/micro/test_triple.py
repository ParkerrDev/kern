"""Integrity and workload checks for the first comparison study."""
import json
from pathlib import Path
import unittest

from evaluation.micro import digest, triple_replay, triple_windows, two_fields, window_comparisons
from evaluation.micro.oracle import HEADER


class Triple(unittest.TestCase):
    def test_first_difference(self):
        cases = triple_windows.CASES
        self.assertEqual(cases[:len(window_comparisons.CASES)],window_comparisons.CASES)
        self.assertEqual(len(set(cases)),32)
        for n,stride,first,count in cases:
            v,reply = window_comparisons.payload(n,stride,first,count)
            _,offset,width,a,b,needle = HEADER.unpack_from(v.packet)
            self.assertEqual((width,offset,16*(needle+1),b),(n,13,stride,a))
            self.assertEqual(a,13+(count-1)*stride+n)
            data = v.packet[HEADER.size:]
            self.assertEqual(len(data),a+b)
            expected = bytearray([0])
            for i in range(offset,a-n+1,stride):
                length = n if first<0 else first
                self.assertEqual(data[i:i+length],data[a+i:a+i+length])
                if first<0:
                    expected.append(1)
                    continue
                j = i+first
                self.assertEqual({data[j],data[a+j]},{0,255})
                self.assertEqual(data[j:j+2],data[a+j:a+j+2][::-1])
                expected.append(2 if data[j] else 0)
            self.assertEqual(reply,expected)

    def test_controls(self):
        folders = [triple_replay.HISTORY/name for name in ("ordered","compact")]
        sizes = [triple_replay.check_files(folder) for folder in folders]
        for name,study in triple_replay.STUDIES.items():
            cases = study.programs()
            a,b = [json.loads((folder/(name+".json")).read_bytes()) for folder in folders]
            for report,table in zip((a,b),sizes,strict=True):
                self.check_report(report,study,cases)
                for key in report["inputs"]["programs"]:
                    self.assertGreater(table[name+"/"+key],0)
            x,y = a["inputs"],b["inputs"]
            for key in ("modules","libc","prior","cases"):
                self.assertEqual(x[key],y[key])
            for key in ("tools","programs"):
                self.assertEqual(x[key].keys(),y[key].keys())
                changed = {k for k,v in x[key].items() if v!=y[key][k]}
                self.assertEqual(changed,{"kern-cross"} if key=="tools" else
                                 {mode+"/Kern" for mode,_ in cases})

    def check_report(self,report,study,cases):
        inputs = report["inputs"]
        self.assertEqual(inputs["study"],digest(Path(study.__file__).read_bytes()))
        for module,value in inputs["modules"].items():
            self.assertTrue(module.startswith("evaluation.micro."))
            self.assertEqual(value,digest(Path(__file__).with_name(module.split(".")[-1]+".py").read_bytes()))
        self.assertEqual(inputs["cases"],{k:[digest(v.packet),digest(a)] for (_,k),(v,a) in cases.items()})
        self.assertEqual(tuple(r["seed"] for r in report["observations"]),study.SEEDS)
        self.assertEqual(set(inputs["programs"]),{f"{m}/{p}" for m,_ in cases for p in two_fields.NAMES})
        for m in {mode for mode,_ in cases}:
            programs = inputs["programs"]
            self.assertEqual(programs[m+"/Kern"]["source"],programs[m+"/Prior"]["source"])
        self.assertEqual(set(report["measurements"]),
                         {f"{m}/{k}/{p}" for m,k in cases for p in two_fields.NAMES[1:]})
        self.assertEqual(set(report["verdicts"]),set(report["measurements"]))
        for k,rows in report["measurements"].items():
            self.assertEqual(len(rows),2)
            self.assertEqual(report["verdicts"][k],two_fields.verdict(rows))
