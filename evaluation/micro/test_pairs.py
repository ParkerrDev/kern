"""Check the partial-window oracle and continuity of the three original comparisons."""
import json
from pathlib import Path
import unittest

from evaluation.micro import argument_replay, digest, pair_edges, pair_replay, two_fields
from evaluation.micro.oracle import HEADER


class Pairs(unittest.TestCase):
    def test_positions(self):
        for width in pair_edges.WIDTHS:
            for kind in pair_edges.KINDS:
                item,reply = pair_edges.packet(width,kind)
                _,start,n,a,b,needle = HEADER.unpack_from(item.packet)
                step = 16*(needle+1)
                self.assertTrue(0<=start<16 and width<=step<width+16)
                self.assertEqual((width,a),(n,b))
                left,right = item.packet[HEADER.size:HEADER.size+a],item.packet[HEADER.size+a:]
                self.assertEqual(len(right),b)
                # An independent byte loop checks the earliest mismatch,
                # including cases where later differences have the opposite sign.
                want = bytearray([0])
                seen = set()
                for pos in range(start,a-n+1,step):
                    order = 1
                    for i in range(n):
                        x,y = left[pos+i],right[pos+i]
                        if x!=y:
                            order = 2 if x>y else 0
                            seen.add(i)
                            break
                    want.append(order)
                self.assertEqual(bytes(want),reply)
                if kind=="mixed":
                    self.assertEqual(seen,set(range(n)))
                    self.assertEqual(set(reply[1:]),{0,1,2})
                else:
                    self.assertEqual(seen,{"equal":set(),"first":{0},"last":{n-1}}[kind])

    def test_measurements(self):
        for profile in pair_replay.PROFILES:
            with self.subTest(profile=profile):
                self.check_profile(pair_replay.HISTORY/profile)

    def test_strided(self):
        self.check_profile(pair_replay.STRIDED,pair_replay.HISTORY/"early")
        fields = json.loads((pair_replay.STRIDED/"fields.json").read_bytes())
        programs = fields["inputs"]["programs"]
        for mode in ("prepared","process"):
            self.assertEqual(programs[mode+"/Prior"],programs[mode+"/Kern"])

    def test_strided_hosts(self):
        root = pair_replay.STRIDED
        hosts = json.loads((root/"hosts.json").read_bytes())
        self.assertEqual(set(hosts),set(argument_replay.STUDIES)|{"edges"})
        for study,rows in hosts.items():
            results = json.loads((root/(study+".json")).read_bytes())
            for row,note in zip(rows,results["observations"],strict=True):
                self.assertEqual(row["samples"],note["samples"])
                self.assertEqual(row["risks"],note["risks"])
                self.assertNotIn(note["cpu"],row["observer_cpus"])
                self.assertGreater(row["readings"],1)
                self.assertIn("cpu/busy_pct",row["metrics"])

    def check_profile(self,folder,previous=argument_replay.HISTORY):
        receipt = json.loads((folder/"receipts.json").read_bytes())
        self.assertEqual(receipt["sha256"],argument_replay.hashes(folder))
        self.assertEqual(receipt["edges"],pair_replay.edge_files(folder))
        pair_replay.bind(folder)
        for name,study in dict(argument_replay.STUDIES,edges=pair_edges).items():
            report = json.loads((folder/(name+".json")).read_bytes())
            meta = report["inputs"]
            cases = study.programs()
            self.assertEqual(len(cases),dict(edges=32,records=16,fields=32,windows=48)[name])
            self.assertEqual(meta["study"],digest(Path(study.__file__).read_bytes()))
            self.assertEqual(meta["cases"],{k:[digest(v.packet),digest(a)] for (_,k),(v,a) in cases.items()})
            self.assertEqual(tuple(o["seed"] for o in report["observations"]),study.SEEDS)
            keys = {f"{m}/{k}/{p}" for m,k in cases for p in two_fields.NAMES[1:]}
            self.assertEqual(keys,set(report["measurements"]))
            self.assertEqual(keys,set(report["verdicts"]))
            for key,rows in report["measurements"].items():
                self.assertEqual(len(rows),2)
                self.assertEqual(two_fields.verdict(rows),report["verdicts"][key])
            if name=="edges" and previous==argument_replay.HISTORY:
                continue
            old = json.loads((previous/(name+".json")).read_bytes())["inputs"]
            self.assertEqual(meta["cases"],old["cases"])
            self.assertEqual(set(old["programs"]),set(meta["programs"]))
            for key,row in meta["programs"].items():
                self.assertEqual(old["programs"][key]["source"],row["source"])
                if not key.endswith("/Kern"):
                    self.assertEqual(old["programs"][key.replace("/Prior","/Kern")],row)
