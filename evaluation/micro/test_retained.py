"""Integrity checks for the local SSE2 mask studies."""
from collections import Counter
import csv
from itertools import permutations
import json
from pathlib import Path
import unittest

from evaluation.micro import digest, mask_batches, mask_replay, prefix_batches
from evaluation.micro import private_replay, two_fields, window_comparisons
from evaluation.micro.oracle import HEADER
from evaluation.micro.test_private_cache import direction


class Retained(unittest.TestCase):
    def test_windows(self):
        for n,stride,first,count in window_comparisons.CASES:
            request,reply = window_comparisons.payload(n,stride,first,count)
            _,start,width,a,b,needle = HEADER.unpack_from(request.packet)
            self.assertEqual((n,a,stride),(width,b,16*(needle+1)))
            left = memoryview(request.packet)[HEADER.size:HEADER.size+a]
            right = memoryview(request.packet)[HEADER.size+a:]
            self.assertEqual((reply[0],len(reply)),(0,1+count))
            for index,result in enumerate(reply[1:]):
                at = start+index*stride
                if first<0:
                    self.assertEqual(left[at:at+n],right[at:at+n])
                    self.assertEqual(result,1)
                else:
                    self.assertEqual(left[at:at+first],right[at:at+first])
                    x,y = left[at+first],right[at+first]
                    self.assertNotEqual(x,y)
                    self.assertEqual(result,2 if x>y else 0)

    def test_layout_pair(self):
        for name in mask_replay.STUDIES:
            a,b = (json.loads((p/(name+".json")).read_bytes())["inputs"] for p in mask_replay.LAYOUTS)
            self.assertEqual(a["cases"],b["cases"])
            self.assertEqual(a["libc"],b["libc"])
            for key,x in a["programs"].items():
                y = b["programs"][key]
                self.assertEqual(x["source"],y["source"])
                self.assertEqual(x["image"]!=y["image"],key.endswith("/Kern"),key)

    def test_intervals(self):
        for folder in mask_replay.LAYOUTS:
            with self.subTest(layout=folder.name):
                self.check_intervals(folder)

    def check_intervals(self,folder):
        for name,study in mask_replay.STUDIES.items():
            report = json.loads((folder/(name+".json")).read_bytes())
            inputs = study.programs()
            self.assertEqual(report["inputs"]["study"],digest(Path(study.__file__).read_bytes()))
            self.assertEqual(report["inputs"]["cases"],{k:[digest(v.packet),digest(a)]
                                                        for (_,k),(v,a) in inputs.items()})
            self.assertEqual(tuple(r["seed"] for r in report["observations"]),study.SEEDS)
            self.assertEqual(set(report["measurements"]),{f"{m}/{k}/{p}" for m,k in inputs
                                                          for p in two_fields.NAMES[1:]})
            for key,rows in report["measurements"].items():
                self.assertEqual(len(rows),2)
                self.assertEqual(report["verdicts"][key],two_fields.verdict(rows))

    def test_probes(self):
        for folder in mask_replay.LAYOUTS:
            with self.subTest(layout=folder.name):
                self.check_probes(folder)

    def check_probes(self,folder):
        manifest = json.loads((folder/private_replay.MANIFEST).read_bytes())
        self.assertEqual(manifest["sha256"],digest((folder/private_replay.DATA).read_bytes()))
        expected = {k for p in mask_batches.PROFILES for _,_,k in private_replay.records(p)}
        self.assertEqual(set(manifest["helpers"]),expected)
        for k,r in manifest["helpers"].items():
            self.assertEqual(r["runner"],digest(Path(mask_batches.__file__).read_bytes()))
            self.assertEqual(r["timer"],digest(Path(prefix_batches.__file__).read_bytes()))
            self.assertEqual(r["libc"],manifest["helpers"]["fresh/original1"]["libc"])

    def test_controls(self):
        for folder in mask_replay.LAYOUTS:
            with self.subTest(layout=folder.name):
                self.check_controls(folder)

    def check_controls(self,folder):
        for profile in mask_batches.PROFILES:
            plan = mask_batches.schedule(profile,"original",1)
            self.assertEqual(len(plan),318*66)
            cells = Counter(key for block,key,row in plan if block>=0)
            self.assertEqual(set(cells.values()),{60})
            self.assertEqual(Counter(row[7:] for block,key,row in plan if block>=0 and key=="c/4096/128"),
                             Counter({p:10 for p in permutations(range(3))}))
            with (folder/(profile+".csv")).open() as source:
                rows = list(csv.DictReader(source))
            self.assertEqual(len(rows),len(cells))
            self.assertEqual(set(cells),{"/".join(r[k] for k in ("batch","bytes","first")) for r in rows})
            for row in rows:
                for peer in ("prior","libc"):
                    outcome = direction(row,peer) if direction(row,"identical")=="open" else "open"
                    self.assertEqual(row[peer],outcome,(profile,row))
