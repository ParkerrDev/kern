"""Audit the list statements, the independent translation and the measured files."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from evaluation.proof_tasks import ROOT, digest
from evaluation.proof_tasks.list_cost import REPORT, analyze, changes
from evaluation.proof_tasks.sequences import EXAMPLE, Lists, certificate, verify


class SequenceProofs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = EXAMPLE.read_text()
        cls.data = json.loads(REPORT.read_bytes())

    def test_replay(self):
        kernel = verify(self.source)
        self.assertEqual(self.data["kernel"],kernel)
        self.assertEqual(kernel["audit"]["axioms"],[])
        self.assertEqual(kernel["audit"]["replayed"],["Tasks","Reference"])
        self.assertEqual([r["id"] for r in kernel["cases"]], [f"BS-PROOF-00{i}" for i in (28,29,30)])
        self.assertEqual(kernel["audit"]["proof_sha256"], digest(certificate(self.source).encode()))
        self.assertEqual(self.data["elapsed_ms"], analyze(self.data))
        for version, label in (("scan","previous"),("seq","current")):
            trace = json.loads((ROOT.parent/f"evidence/{version}.json").read_bytes())[0]
            self.assertEqual(trace["compiler_sha256"], self.data["images"][label]["binary"])
        previous = json.loads((REPORT.parent/"proof-addition.json").read_bytes())
        for key in ("Lean","Bend"):
            self.assertEqual(self.data["images"][key]["binary"],previous["images"][key]["binary"])
        self.assertEqual(previous["images"]["Kern"]["source"],self.data["images"]["previous"]["source"])

    def test_reject_false_claims(self):
        for mutation in changes("Kern", self.source.encode()):
            with self.assertRaisesRegex(ValueError, "Reference.lean:.*error"):
                verify(mutation.decode())
        # Replacing reverse with identity still makes it an involution.
        # Remove its helper and verify that the definition bridge objects.
        altered = self.source.replace("join(prev,cons(head,nil(A)))", "cons(head,prev)")
        altered = altered.replace(" using rev_last(rev(xs),head)", "")
        altered = "\n".join(line for line in altered.splitlines() if "law rev_last" not in line)
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp)/"identity.kn"
            file.write_text(altered)
            subprocess.run([ROOT.parents[1]/"kern","check",file,"--no-solver"],
                           timeout=10, check=True, capture_output=True)
        self.assertIn("theorem k_rev_agrees", certificate(altered))
        with self.assertRaisesRegex(ValueError,"Reference.lean:.*error"):
            verify(altered)

    def test_domain_and_coverage(self):
        for old,new in (("nil(B)","nil(A)"), ("f:A>B","f:B>A"), ("f(head)","f(xs)"),
                        ("len(xs)","len(head)"), ("rev_last(rev(xs),head)","reverse_twice(xs)"),
                        ("by xs using","by unknown using"), ("head,prev","head,join(xs,ys)")):
            with self.subTest(new=new), self.assertRaises(ValueError):
                Lists(self.source.replace(old,new,1)).module()
        for suffix in ("\0", " axiom bad(x)=true", " seq{}"):
            with self.assertRaises(ValueError):
                certificate(self.source + suffix)
        # The syntax front end translates the proof, including the
        # step-only lemma. It must not strengthen the empty branch.
        proof = certificate(self.source)
        self.assertIn("rw [(k_rev_last (k_rev v_xs) vHead)]", proof)
        self.assertNotIn("vHead", "".join(l for l in proof.splitlines() if "| nil =>" in l))

    def test_receipts(self):
        for problem in ("partial","score","order","omitted","time","memory","verdict","probe","image","harness"):
            d = deepcopy(self.data)
            row = d["samples"][3]["trials"][0]
            if problem=="partial":
                d["samples"].pop()
            elif problem=="score":
                d["plan"]["scored"] = True
            elif problem=="order":
                d["samples"][0]["trials"].reverse()
            elif problem=="omitted":
                d["samples"][2]["trials"].pop()
            elif problem=="time":
                row["ns"] = 0
            elif problem=="memory":
                row["peak_kib"] = -1
            elif problem=="verdict":
                row["status"] = 1
            elif problem=="probe":
                d["images"]["Kern"]["mutations"][1]["status"] = 0
            elif problem=="image":
                d["images"]["previous"]["binary"] = d["images"]["Kern"]["binary"]
            else:
                d["harness"]["sequences.py"] = "0"*64
            with self.subTest(problem=problem), self.assertRaises(ValueError):
                analyze(d)
