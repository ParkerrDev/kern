"""Reject altered checks, warmups, measurements, definitions and baselines."""
from copy import deepcopy
import json
import unittest

from evaluation.proof_tasks import ROOT, digest
from evaluation.proof_tasks.set_cost import REPORT, analyze, changes, inputs, modules
from evaluation.proof_tasks.sets import EXAMPLE, verify


class SetCosts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(REPORT.read_bytes())

    def test_measured_files(self):
        self.assertEqual(digest(REPORT.read_bytes()),"115a60b365343d24040818c164eb03882d987ec8be4b0f99d71905b2ff397504")
        self.assertEqual(self.data["kernel"],verify(EXAMPLE.read_text()))
        self.assertEqual(analyze(self.data),self.data["elapsed_ms"])
        self.assertEqual(self.data["elapsed_ms"]["family_size"],3)
        before = json.loads((REPORT.parent/"proof-sequences.json").read_bytes())
        for key in ("Lean","Bend"):
            self.assertEqual(self.data["images"][key]["binary"],before["images"][key]["binary"])
        for key in ("previous","current"):
            for field in ("tokens","source","bytes"):
                self.assertEqual(self.data["images"][key][field],before["images"]["Kern"][field])

    def test_rebuild_driver(self):
        fresh = inputs(fresh=True)
        self.assertNotEqual(fresh["set_cost.py"],self.data["inputs"]["set_cost.py"])
        current = ("set_cost.py", "../stats/timings.py")
        live = {name: digest((ROOT/name).read_bytes()) for name in current}
        self.assertEqual(fresh, self.data["inputs"] | live)
        for name in current:
            with self.subTest(path=name), self.assertRaisesRegex(ValueError, "different harness"):
                analyze(dict(self.data, inputs=self.data["inputs"] | {name: live[name]}))
        with self.assertRaises(ValueError):
            analyze(self.data,fresh=True)
        with self.assertRaises(ValueError):
            analyze(dict(self.data,inputs=fresh))

    def test_proof_mutations(self):
        for key in ("Kern","Lean","Bend"):
            probes = self.data["images"][key]["mutations"]
            self.assertEqual(len(probes),2)
            for i,raw in enumerate(changes(key,modules()[key])):
                self.assertEqual(probes[i]["source"],digest(raw))
                if key=="Kern":
                    with self.assertRaisesRegex(ValueError,"Reference.lean:.*error"):
                        verify(raw.decode())

    def test_bad_records(self):
        for path,value in [
            (("plan","scored"),True), (("plan","blocks"),1), (("inputs","sets.py"),""),
            (("kernel","audit","axioms"),["propext"]), (("kernel","audit","replayed"),[]),
            (("images","Kern","mutations",0,"status"),0), (("images","Lean","mutations"),[]),
            (("images","Bend","mutations",1,"err"),""),
            (("images","previous","binary"),self.data["images"]["current"]["binary"]),
            (("images","Kern","source"),"0"*64), (("samples",0,"trials",0,"status"),1),
            (("samples",15,"trials",2,"ns"),0), (("samples",21,"trials",2,"peak_kib"),-1),
            (("samples",18,"trials",3,"cpu_ms"),float("nan")), (("samples",2,"index"),8),
            (("samples",6,"trials",1,"name"),"other"), (("samples",24,"trials",4,"err"),"failure"),
            (("samples",20,"trials"),[]), (("samples",),self.data["samples"][:-1]),
        ]:
            with self.subTest(path=path):
                data = deepcopy(self.data)
                target = data
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = value
                with self.assertRaises(ValueError):
                    analyze(data)
