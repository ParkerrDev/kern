"""Check the input selection, control images and timing records."""
import json
from pathlib import Path
import unittest

from evaluation.micro import argument_records, argument_replay, digest, triple_replay, two_fields
from evaluation.micro.oracle import HEADER


class Arguments(unittest.TestCase):
    def test_records(self):
        for width in argument_records.WIDTHS:
            for mixed in (False,True):
                item,answer = argument_records.records(width,mixed)
                _,start,n,a,b,needle = HEADER.unpack_from(item.packet)
                self.assertEqual((start,n,a,b),(0,width,1048576,1048576))
                stride = (needle+1)*16
                self.assertEqual(stride,max(16,width))
                data = item.packet[HEADER.size:]
                expected = bytearray([0])
                for i in range(0,a,stride):
                    left,right = data[i:i+width],data[a+i:a+i+width]
                    expected.append(1 if left==right else 2 if left>right else 0)
                self.assertEqual(expected,answer)
                self.assertEqual(set(answer[1:]),{0,1,2} if mixed else {1})

    def test_studies(self):
        folder = argument_replay.HISTORY
        receipt = json.loads((folder/"receipts.json").read_bytes())
        self.assertEqual(receipt["sha256"],argument_replay.hashes(folder))
        runs = {}
        for name,study in argument_replay.STUDIES.items():
            report = json.loads((folder/(name+".json")).read_bytes())
            meta = report["inputs"]
            runs[name] = meta
            cases = study.programs()
            self.assertEqual(meta["study"],digest(Path(study.__file__).read_bytes()))
            self.assertEqual(meta["cases"],{k:[digest(v.packet),digest(a)] for (_,k),(v,a) in cases.items()})
            self.assertEqual(tuple(r["seed"] for r in report["observations"]),study.SEEDS)
            keys = {f"{m}/{k}/{p}" for m,k in cases for p in two_fields.NAMES[1:]}
            self.assertEqual(set(report["measurements"]),keys)
            self.assertEqual(set(report["verdicts"]),keys)
            for k,rows in report["measurements"].items():
                self.assertEqual(len(rows),2)
                self.assertEqual(report["verdicts"][k],two_fields.verdict(rows))
            modes = {m for m,_ in cases}
            self.assertEqual(set(meta["programs"]),{f"{m}/{p}" for m in modes for p in two_fields.NAMES})
            for mode in modes:
                key = name+"/"+mode
                self.assertLess(receipt["bytes"][key+"/Kern"],receipt["bytes"][key+"/Prior"])
        for name in ("windows","fields"):
            old = triple_replay.HISTORY/"ordered"/(name+".json")
            before = json.loads(old.read_bytes())["inputs"]
            study = runs[name]
            self.assertEqual(before["cases"],{k:study["cases"][k] for k in before["cases"]})
            for p,record in study["programs"].items():
                self.assertEqual(before["programs"][p]["source"],record["source"])
                if not p.endswith("/Kern"):
                    self.assertEqual(before["programs"][p.replace("/Prior","/Kern")],record)
        self.assertEqual(runs["windows"]["programs"],runs["records"]["programs"])
        self.assertEqual(len(runs["windows"]["cases"]),48)
        self.assertEqual(len(runs["records"]["cases"]),16)
