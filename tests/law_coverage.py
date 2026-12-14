"""Exercise checked laws, disagreement witnesses and independently replayable queries."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import law_coverage as coverage


class Laws(unittest.TestCase):
    def check(self, program, rules, expected="unique"):
        raw, status = coverage.analyze(program, rules)
        self.assertEqual((raw["status"], status), (expected, int(expected == "ambiguous")))
        script, code = coverage.analyze(program, rules, emit=True)
        self.assertEqual(code, 0)
        self.assertEqual(sha256(script.encode()).hexdigest(), raw["query_sha256"])
        self.assertNotIn("Fv_main", script)
        if expected == "ambiguous":
            for i, n in enumerate(raw["inputs"]):
                script += f"(assert (= input_{i} {literal(n)}))\n"
            for name, n in zip(("first", "second"), raw["outputs"], strict=True):
                script += f"(assert (= {name} {literal(n)}))\n"
            script += "(check-sat)\n"
        proc = subprocess.run([".venv/bin/z3", "-in"], input=script.encode(), timeout=8,
                              capture_output=True, check=True)
        self.assertEqual(proc.stdout, b"unsat\n" if expected == "unique" else b"sat\nsat\n")
        return raw

    def test_program_pilot(self):
        for case in ("clamp", "median", "between"):
            with self.subTest(case=case):
                self.check(Path(f"bench/compact/{case}.kn").read_bytes(),
                           Path(f"bench/{case}.laws.kn").read_bytes())

    def test_wrap_and_missing_case(self):
        program = Path("examples/odd.kn").read_bytes()
        rules = Path("examples/odd.laws.kn").read_bytes()
        self.assertEqual(self.check(program, rules)["laws"], 4)
        missing = b"\n".join(rules.splitlines()[1:])
        witness = self.check(program, missing, "ambiguous")
        self.assertLess(witness["inputs"][0], -(2**62))
        self.assertEqual(witness["applicable"], [3])
        self.assertTrue(all(n % 2 for n in witness["outputs"]))

    def test_outlier_policy(self):
        program = Path("examples/anomaly.kn").read_bytes()
        laws = Path("examples/outlier.laws.kn").read_bytes()
        # The three middle positions and invalid branch suffice on their own.
        result = self.check(program, laws[:laws.index(b"never far_ab")])
        self.assertEqual(result["laws"], 4)
        self.assertEqual(self.check(program, laws)["laws"], 7)
        missing = laws[:laws.index(b"law invalid")]
        witness = self.check(program, missing, "ambiguous")
        self.assertEqual(witness["applicable"], [])
        self.assertTrue(any(n < -2**31 or n >= 2**31 for n in witness["inputs"]))

    def test_range(self):
        limits = Path("examples/ceiling.laws.kn").read_bytes()
        original = Path("bench/compact/clamp.kn").read_bytes()
        for cap in (99, 100):
            changed = original.replace(b"100", str(cap).encode())
            witness = self.check(changed, limits, "ambiguous")
            a, b = witness["outputs"]
            self.assertTrue(0 <= a < b <= 100)
            self.assertEqual(witness["reason"], "multiple outputs")

    def test_gap(self):
        program = b"fn main(x)=x"
        rules = b"law left(x) req x<0 = main(x)==x\nlaw right(y) req y>0 = main(y)==y"
        failure = self.check(program, rules, "ambiguous")
        self.assertEqual(failure["applicable"], [])
        self.assertEqual(failure["inputs"], [0])
        self.assertEqual(failure["reason"], "uncovered input")
        self.check(program, rules + b"\nlaw zero(a) req a==0 = main(a)==0")

    def test_permutation_and_overlapping_bounds(self):
        program = b"fn main(a,b)=min(a,b)"
        rules = b"law lo(y,x)=main(x,y)>=min(x,y)\nnever hi(a,b)=main(a,b)>min(a,b)"
        self.check(program, rules)
        self.check(b"fn main(x,y)=if x==y {x} else {y}",
                   b"law ordered(y,x)=main(x,y)==y")
        self.check(b"fn main(x)=x", b"law twice(x)=main(x)<=x && main(x)>=x")

    def test_nullary(self):
        self.check(b"fn main()=11", b"law fixed()=main()==11")
        result = self.check(b"fn main()=11", b"law high()=main()>10", "ambiguous")
        self.assertEqual(result["inputs"], [])

    def test_reject_unproved_or_unsupported(self):
        for program, rules in [
            (b"fn main(x)=x", b"law wrong(x)=main(x)==0"),
            (b"fn main(x)=x", b"law empty(x)=main(x)==main(x)"),
            (b"fn main(x)=x", b"law narrow(x)=main(main(x))==x"),
            (b"fn main(x)=x", b"law sample()=main(3)==3"),
            (b"fn main(x)=x", b"law side(x) req main(x)>0 = main(x)==x"),
            (b"fn main(a,b)=min(a,b)", b"law sym(a,b)=main(a,b)==main(b,a)"),
            (b"fn helper(x)=x\nfn main(x)=helper(x)", b"law other(x)=main(x)==helper(x)"),
        ]:
            with self.subTest(rule=rules), self.assertRaises(ValueError):
                coverage.analyze(program, rules)

    def test_unbalanced_export(self):
        export = coverage.compile_laws(b"fn main(a)=a", b"law same(a)=main(a)==a")
        for bad in (export + "(pop)\n", export + "(push)\n", export.replace("Wv_main", "Wv_other")):
            with self.assertRaises(ValueError):
                coverage.query(bad)

    def test_cli_diagnostics(self):
        with tempfile.TemporaryDirectory() as folder:
            laws = Path(folder)/"bad.kn"
            laws.write_text("law wrong(x)=main(x)==123")
            args = [sys.executable, "-B", "tools/law_coverage.py", "bench/compact/clamp.kn", "--laws", laws]
            proc = subprocess.run(args, capture_output=True, timeout=10)
            self.assertEqual((proc.returncode, proc.stdout), (2, b""))
            self.assertEqual(json.loads(proc.stderr)["status"], "unverified")
            self.assertIn(b"E34", proc.stderr)


def literal(n):
    return str(n) if n >= 0 else f"(- {-n})"


if __name__ == "__main__":
    unittest.main(verbosity=2)
