"""Check the input limits, exact record answers and identical-image controls."""
import csv
import json
from pathlib import Path
import unittest

from evaluation.micro import digest, images, scan_loops as study, scan_restart
from evaluation.micro import single_search, two_fields
from evaluation.micro.oracle import HEADER


def records():
    return json.loads((study.PUBLISHED/"programs.json").read_bytes())


class RecordLoops(unittest.TestCase):
    def test_loss_coverage(self):
        with (scan_restart.PUBLISHED/"helpers.csv").open() as stream:
            losses = {(int(r["bytes"]),int(r["first"])) for r in csv.DictReader(stream)
                      if r["batch"]=="loop128" and r["prior"]=="slower"}
        self.assertEqual(losses,{(256,191),(4096,191),(131072,128)})
        for w,p in losses:
            if 128*w+15 <= 1<<20:
                self.assertEqual(study.CASES[f"128-{w}-{p}"],(w,(p,)*128))
            else:
                self.assertEqual(study.CASES["7-131072-128"],(w,(p,)*7))
                self.assertEqual(study.CASES["128-8191-128"],(8191,(p,)*128))
                self.assertNotIn(f"128-{w}-{p}",study.CASES)

    def test_separate_fields(self):
        for (_,k),(request,reply) in study.programs("controls").items():
            width,hits = study.CASES[k]
            _,start,size,left,right,key = HEADER.unpack_from(request.packet)
            self.assertEqual((start,size,left,right),(13,1+width*len(hits),size+14,0))
            self.assertLessEqual(left,1<<20)
            body = request.packet[HEADER.size+start:HEADER.size+start+size]
            self.assertEqual(body[0],len(hits))
            result = bytearray([0])
            for i,p in enumerate(hits):
                at = 1+i*width
                found = body[at:at+width].find(bytes([key]))
                self.assertEqual(width if found<0 else found,p)
                result.extend(p.to_bytes(8,"little"))
            self.assertEqual(result,reply)

    def test_executed_code(self):
        reports = records()["reports"]
        inputs = reports["programs"]["inputs"]
        old = json.loads((scan_restart.PUBLISHED/"programs.json").read_bytes())["reports"]["0"]["inputs"]
        self.assertEqual(inputs["programs"],old["programs"])
        self.assertEqual(inputs["libc"],old["libc"])
        self.assertEqual(reports["controls"]["inputs"],dict(inputs,copies=single_search.COPIES))
        self.assertEqual(inputs["trace"]["emulator"],old["trace"]["emulator"])
        for name in ("Kern","Prior"):
            for key,(_,hits) in study.CASES.items():
                site = inputs["trace"]["runs"][name][key]
                self.assertEqual(site["calls"],len(hits))
                probing = any(hit>=192 for hit in hits)
                self.assertEqual((site["cpuid"],site["xgetbv"]),(3,1) if probing else (0,0))

    def test_pairs_and_controls(self):
        data = records()
        self.assertEqual(data["sha256"],digest((study.PUBLISHED/"samples.xz").read_bytes()))
        for group,seeds in study.SEEDS.items():
            r = data["reports"][group]
            inputs = r["inputs"]
            self.assertEqual(inputs["runner"],digest(Path(study.__file__).read_bytes()))
            rows = study.programs(group)
            self.assertEqual(inputs["cases"],{k:[digest(v.packet),digest(a)] for (_,k),(v,a) in rows.items()})
            peers = ("Prior","Same","Base","Twin") if group=="controls" else two_fields.NAMES[1:]
            modes = ("prepared",) if group=="controls" else images.MODES
            self.assertEqual(set(r["measurements"]),{f"{m}/{k}/{p}" for m in modes for k in study.CASES for p in peers})
            self.assertEqual({k:two_fields.verdict(v) for k,v in r["measurements"].items()},r["verdicts"])
            for seed,row in zip(seeds,r["observations"],strict=True):
                self.assertEqual(row["seed"],seed)
                for key in ("cpu","profile","ac","risks","changes","samples"):
                    self.assertEqual(row[key],r["host"][str(seed)][key])
        controls = data["reports"]["controls"]
        for key in study.CASES:
            prior,same,base,twin = [controls["verdicts"][f"prepared/{key}/{p}"] for p in ("Prior","Same","Base","Twin")]
            expected = prior if prior==base and same==twin=="open" else "open"
            self.assertEqual(controls["outcomes"][key],expected)
