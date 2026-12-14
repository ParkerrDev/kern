"""Challenge the statement bridge and both proof timing records."""
import copy
import json
import unittest

from evaluation.proof_tasks import ROOT, digest, fixtures, replay
from evaluation.proof_tasks.addition import REPORT, INITIAL, TOOLS, analyze, check, modules, mutations
from evaluation.proof_tasks.naturals import EXAMPLE, Translation, certificate


class Addition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = json.loads(REPORT.read_bytes())
        cls.module = EXAMPLE.read_text()
        cls.model, _, cases = fixtures()
        cls.cases = [cases[f"PT-00{i}"][0] for i in range(1,4)]

    def test_clean_kernel_replay(self):
        check(self.raw)
        kernel = self.raw["kernel"]
        self.assertEqual(kernel["audit"]["axioms"], [])
        self.assertEqual(kernel["audit"]["replayed"], ["Tasks","Reference"])
        self.assertEqual([r["id"] for r in kernel["cases"]], [f"BS-PROOF-00{x}" for x in (25,26,27)])
        self.assertEqual(kernel["audit"]["proof_sha256"], digest(certificate(self.module).encode()))

    def test_identity(self):
        host = json.loads((ROOT.parent/"evidence/induction.json").read_bytes())[0]
        self.assertEqual(host["compiler_sha256"], self.raw["images"]["Kern"]["binary"])
        for name in ("addition.py","naturals.py"):
            self.assertEqual(self.raw["harness"][name], digest((ROOT/name).read_bytes()))
        self.assertEqual(self.raw["initial"], digest(INITIAL.read_bytes()))

    def test_independent_rejections(self):
        for source in mutations("Kern",self.module.encode()):
            proof = certificate(source.decode())
            with self.assertRaisesRegex(ValueError, "Reference.lean:.*error"):
                replay(self.model, proof, self.cases)
        # A different true fact cannot serve as the required right identity.
        proof = certificate(self.module.replace("plus(x,0) == x", "plus(x,0) == plus(x,0)"))
        with self.assertRaisesRegex(ValueError, "Reference.lean:.*error"):
            replay(self.model, proof, self.cases)

        # This final theorem remains trivially true and has no consumers
        # inside the block. The PT003 bridge must reject the replacement.
        proof = certificate(self.module.replace("== plus(y,x) by x", "== plus(x,y) by x"))
        with self.assertRaisesRegex(ValueError, "Reference.lean:.*error"):
            replay(self.model, proof, self.cases)

    def test_translation_scope(self):
        for program in ("nat {law bad(x)=f(x)==0}", "nat {rec f(x)=0|f(x)}",
                        "nat {law bad(x)=x==x using bad(x)}", "nat {law bad(x)=x==prev}",
                        self.module + "\naxiom bad(x)=true", self.module+"\0",
                        self.module.replace("right_zero(y)", "right_zero(x,y)")):
            with self.assertRaises(ValueError):
                Translation(program).module()
        self.assertNotEqual(certificate(self.module), certificate(self.module.replace("succ(prev)", "prev")))
        self.assertIn("rw [(k_right_step v_y v_x)]", certificate(self.module))

    def test_measurement_integrity(self):
        for issue in ("missing","mutant","harness","oracle","order","time","cpu","memory","control","scored"):
            data = copy.deepcopy(self.raw)
            trial = data["blocks"][3]["trials"][1]
            if issue == "missing":
                data["blocks"].pop()
            if issue == "mutant":
                data["images"]["Bend"]["mutations"][2]["err"] = ""
            if issue == "harness":
                data["launcher"]["source"] = "0"*64
            if issue == "oracle":
                trial["out"] += "unchecked"
            if issue == "order":
                data["blocks"][0]["trials"].reverse()
            if issue == "time":
                trial["ns"] = 0
            if issue == "cpu":
                trial["cpu_ms"] = -1
            if issue == "memory":
                trial["peak_kib"] = 0
            if issue == "control":
                data["images"]["Lean"]["source"] = "a"*64
            if issue == "scored":
                data["scored"] = True
            with self.subTest(issue=issue), self.assertRaises(ValueError):
                analyze(data)

    def test_full_inputs(self):
        originals = modules()
        self.assertEqual(set(originals), set(TOOLS))
        for name in TOOLS:
            wrong = list(mutations(name, originals[name]))
            self.assertEqual(len(set(wrong)), 4)
            self.assertNotIn(originals[name], wrong)
