"""Check the partial-window oracle and continuity of the three original comparisons."""
import json
from pathlib import Path
import unittest

from evaluation.micro import argument_replay, digest, group_records, pair_edges, pair_replay, two_fields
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

    def test_identical_field_controls(self):
        for root in (pair_replay.STRIDED,pair_replay.GROUPS,pair_replay.PHASE):
            fields = json.loads((root/"fields.json").read_bytes())
            programs = fields["inputs"]["programs"]
            for mode in ("prepared","process"):
                self.assertEqual(programs[mode+"/Prior"],programs[mode+"/Kern"])

    def test_groups(self):
        self.check_profile(pair_replay.GROUPS,pair_replay.STRIDED)
        self.check_profile(pair_replay.PHASE,pair_replay.STRIDED)
        for name in (*argument_replay.STUDIES,"edges","groups"):
            first,second = [json.loads((root/(name+".json")).read_bytes())["inputs"]
                            for root in (pair_replay.GROUPS,pair_replay.PHASE)]
            self.assertEqual(set(first["tools"]),set(second["tools"]))
            for tool,info in first["tools"].items():
                if tool=="kern-cross":
                    self.assertNotEqual(info["sha256"],second["tools"][tool]["sha256"])
                else:
                    self.assertEqual(info,second["tools"][tool])
            for key in ("cases","prior","libc","study","modules"):
                self.assertEqual(first[key],second[key])
            for key,row in first["programs"].items():
                self.assertEqual(row["source"],second["programs"][key]["source"])
                if not key.endswith("/Kern"):
                    self.assertEqual(row,second["programs"][key])
        for width in group_records.WIDTHS:
            for kind in group_records.KINDS:
                item,reply = group_records.packet(width,kind)
                _,start,n,a,b,needle = HEADER.unpack_from(item.packet)
                self.assertEqual((n,a),(width,b))
                step = (needle+1)*16
                self.assertTrue(n<step<=n+16)
                raw = item.packet[HEADER.size:]
                self.assertEqual(len(raw),a+b)
                # Check every record and the first difference independently.
                actual = bytearray([0])
                for pos in range(start,a-n+1,step):
                    for i in range(pos,pos+n):
                        if raw[i]!=raw[a+i]:
                            actual.append(2 if raw[i]>raw[a+i] else 0)
                            break
                    else:
                        actual.append(1)
                self.assertEqual(actual,reply)
                if kind=="changing":
                    self.assertEqual(set(actual[1+len(actual)//2:]),{1})
                elif kind=="dense":
                    self.assertNotIn(1,actual)

    def test_hosts(self):
        for root in (pair_replay.STRIDED,pair_replay.GROUPS,pair_replay.PHASE):
            self.check_hosts(root)

    def check_hosts(self,root):
        hosts = json.loads((root/"hosts.json").read_bytes())
        self.assertEqual(set(hosts),set(argument_replay.STUDIES)|set(pair_replay.extra_studies(root!=pair_replay.STRIDED)))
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
        extra = pair_replay.extra_studies(folder in (pair_replay.GROUPS,pair_replay.PHASE))
        for name,study in extra.items():
            self.assertEqual(receipt[name],pair_replay.files(folder,name))
            pair_replay.bind(folder,name,study)
        for name,study in (argument_replay.STUDIES|extra).items():
            report = json.loads((folder/(name+".json")).read_bytes())
            meta = report["inputs"]
            cases = study.programs()
            self.assertEqual(len(cases),dict(groups=32,edges=32,records=16,fields=32,windows=48)[name])
            self.assertEqual(meta["study"],digest(Path(study.__file__).read_bytes()))
            self.assertEqual(meta["cases"],{k:[digest(v.packet),digest(a)] for (_,k),(v,a) in cases.items()})
            self.assertEqual(tuple(o["seed"] for o in report["observations"]),study.SEEDS)
            keys = {f"{m}/{k}/{p}" for m,k in cases for p in two_fields.NAMES[1:]}
            self.assertEqual(keys,set(report["measurements"]))
            self.assertEqual(keys,set(report["verdicts"]))
            for key,rows in report["measurements"].items():
                self.assertEqual(len(rows),2)
                self.assertEqual(two_fields.verdict(rows),report["verdicts"][key])
            if name=="groups" or (name=="edges" and previous==argument_replay.HISTORY):
                continue
            old = json.loads((previous/(name+".json")).read_bytes())["inputs"]
            self.assertEqual(meta["cases"],old["cases"])
            self.assertEqual(set(old["programs"]),set(meta["programs"]))
            for key,row in meta["programs"].items():
                self.assertEqual(old["programs"][key]["source"],row["source"])
                if not key.endswith("/Kern"):
                    self.assertEqual(old["programs"][key.replace("/Prior","/Kern")],row)
