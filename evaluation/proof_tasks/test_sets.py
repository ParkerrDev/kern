"""Prove the selected Kern statements and independently challenge their meaning."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from evaluation.proof_tasks.sets import ROOT, EXAMPLE, Sets, certificate, verify
from evaluation.proof_tasks import digest


class SetProofs(unittest.TestCase):
    source = EXAMPLE.read_text()

    def test_replay(self):
        proof = verify(self.source)
        self.assertEqual(proof["audit"]["axioms"],[])
        self.assertEqual(proof["audit"]["replayed"],["Tasks","Reference"])
        self.assertEqual(len(proof["audit"]["declarations"]),8)
        self.assertEqual(proof["audit"]["proof_sha256"],digest(certificate(self.source).encode()))
        self.assertEqual([r["id"] for r in proof["cases"]],["BS-PROOF-0031","BS-PROOF-0032"])

    def test_different_true_claims(self):
        # Projection onto bit zero is still a union homomorphism. The
        # agreement theorem must force membership at *all* indices.
        for old,new in [("head | prev","head | false"), ("== xs by","== union(xs,xs) by"),
                        ("== member(xs,i) || member(ys,i)", "== member(union(xs,ys),i)")]:
            with self.subTest(edit=new), tempfile.TemporaryDirectory() as tmp:
                source = self.source.replace(old,new)
                path = Path(tmp)/"altered.kn"
                path.write_text(source)
                subprocess.run([ROOT.parents[1]/"kern","check",path,"--no-solver"],
                               check=True,timeout=5,capture_output=True)
                with self.assertRaisesRegex(ValueError,"Reference.lean:.*error"):
                    verify(source)

    def test_bad_inputs(self):
        for old,new in [("head || peer","head || i"), ("head || peer","head || xs"),
                        ("| head | prev","| prev | head"), ("| head | prev","| peer | prev"),
                        ("by xs,ys,i","by xs,ys,ys"), ("by xs,ys,i","by i"),
                        ("member(xs,i)","member(i,xs)"), ("| prev","| xs"),
                        ("xs:[bool]","xs:[A]"), ("== xs by","== true by"),
                        ("zip union", "zip prev"), ("||","&&&"), ("seq {","seq { #\n #\n @")]:
            with self.subTest(edit=new),self.assertRaises(ValueError):
                Sets(self.source.replace(old,new)).module()
        with self.assertRaises(ValueError):
            Sets(self.source+"seq { }").module()
