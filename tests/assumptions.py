"""Check the source policy, conditional proof scopes and graph model independently."""
import json
from pathlib import Path
import random
import re
import shutil
import subprocess
import tempfile
import unittest

from evaluation.conformance.axioms import manifest
from recheck_proofs import load_region, run

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = (ROOT/"examples/digit.kn").read_bytes()
TARGETS = ("x86_64", "aarch64")


class Assumptions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.source = self.work/"case.kn"
        self.source.write_bytes(EXAMPLE)
        self.lock = self.work/"approved.json"
        self.output = self.work/"image"
        self.output.write_bytes(b"previous")

    def invoke(self, cmd, *args, code=None, arch="x86_64", cross=False):
        compiler = ROOT/("kern-cross" if cross or arch == "aarch64" else "kern")
        result = subprocess.run([compiler, "--json", cmd, self.source, "--target", arch, *args],
                                cwd=self.work, capture_output=True, timeout=15)
        if code is None:
            expected = b'{"level":"info","action":"check","success":true}\n' if cmd == "check" else b""
            self.assertEqual((result.returncode, result.stderr), (0, expected), (cmd, args))
        else:
            self.assertEqual((result.returncode, result.stdout), (1, b""), (cmd, args))
            row = json.loads(result.stderr)
            self.assertEqual((row["level"], row["code"]), ("error", code), row)
            self.assertEqual(self.output.read_bytes(), b"previous")
        return result.stdout

    def test_graph(self):
        rng = random.Random(6301)
        text, graph = [], []
        for i in range(64):
            chosen = [f"a{rng.randrange(i)}" for _ in range(min(i, 3))]
            rng.shuffle(chosen)
            terms = [f"{n}(x)" for n in chosen] + [f"x != {i}"]
            text.append(f"axiom a{i}(x:int) = " + " && ".join(terms))
            graph.append(("axiom", f"a{i}", *chosen))
        for i in range(64):
            text.append(f"law l{i}(x:int) assuming a{i}(x) = x != {i}")
            graph.append(("law", f"l{i}", f"a{i}"))
        text.append("never bad(x:int) assuming a63(x) && a0(x) && a63(x) = x == 0")
        graph.append(("never", "bad", "a63", "a0"))
        data = "\n".join(text) + "\n"
        self.source.write_text(data)
        for arch in TARGETS:
            output = self.invoke("assumptions", arch=arch)
            self.assertEqual(json.loads(output), manifest(data, arch, graph))
            self.assertGreater(len(output), 4096)
            self.lock.write_bytes(output)
            self.invoke("check", "--policy", self.lock, arch=arch)
            self.lock.write_bytes(output[:-1] + b" ")
            self.invoke("check", "--policy", self.lock, arch=arch, code="E99")
        self.source.write_text(data + "axiom extra() = true")
        self.invoke("assumptions", code="E01")

    def test_exact_bytes(self):
        data = b'# "\\\t\x7f\x80\xfe\xff\r\n' + b"#" + b"c"*8200 + b"\n" + EXAMPLE
        self.source.write_bytes(data)
        approved = self.invoke("assumptions")
        self.assertEqual(approved, self.invoke("assumptions", cross=True))
        self.assertEqual(json.loads(approved)["source"].encode("latin1"), data)
        self.lock.write_bytes(approved)
        self.invoke("check", "--policy", self.lock)
        self.invoke("check", "--policy", self.lock, arch="aarch64", code="E99")
        for altered in (b"", approved[:-1], approved+b"\n", approved+b"\x00",
                        approved.replace(b"nonnegative", b"nonpositiv", 1)):
            self.lock.write_bytes(altered)
            self.invoke("build", "--policy", self.lock, "--map", "-o", self.output, code="E99")
            self.assertFalse(self.output.with_suffix(".kmap").exists())
        self.lock.write_bytes(approved)
        self.invoke("build", "--policy", self.lock, "-o", self.lock, code="E07")
        self.assertEqual(self.lock.read_bytes(), approved)
        self.source.write_bytes(data.replace(b"\xfe", b"\xff"))
        self.invoke("check", "--policy", self.lock, code="E99")

    def test_authority(self):
        reviewed = self.invoke("assumptions")
        self.lock.write_bytes(reviewed)
        for verb in ("check", "symbols", "build", "smt"):
            self.invoke(verb, code="E99")
        for args in (("--strict", "--laws", self.source), ("--laws", self.source),
                     ("--io",), ("--raw",), ("--parallel",)):
            self.invoke("assumptions", *args, code="E99")
            self.invoke("build", "--policy", self.lock, *args, code="E99")
        self.invoke("build", "--strict", "--laws", self.source, code="E99")
        self.invoke("assumptions", "--policy", self.lock, code="E00")
        self.invoke("check", "--policy", self.lock, "--policy", self.lock, code="E00")
        self.invoke("check", "--policy", self.work/"absent", code="E99")
        self.invoke("assumptions", "--no-solver", code="E47")
        self.invoke("build", "--policy", self.lock, "--no-solver", code="E47")
        self.source.write_bytes(b"fn main(x)=x\n")
        self.invoke("check", "--policy", self.lock, code="E99")
        self.invoke("check", "--no-solver")

    def test_lexical_scope(self):
        base = "axiom p(x) = x > 0\n"
        cases = [
            ("axiom bad() = false", "E37"),
            ("axiom bad(x) = p(x) && x < 0", "E37"),
            ("axiom bad(x) = x", "E12"),
            ("axiom bad(x) = bad(x)", "E17"),
            ("axiom bad() = future() axiom future() = true", "E17"),
            ("axiom bad(x) = p()", "E23"),
            ("axiom bad(x) = p(true) && x == 1", "E12"),
            ("axiom ok(x:u8)=x>0 law bad(x) assuming ok(x)=x>0", "E32"),
            ("law bad(x) assuming p(x) && x==0 = false", "E37"),
            ("law bad(x) assuming p(x) = false", "E34"),
            ("never bad(x) assuming p(x) = x == 1", "E35"),
            ("law bad(x) assuming p(x) = x>0 law leak(x)=x>0", "E34"),
            ("law ok(x) assuming p(x) = true law leak(x)=ok(x)", "E17"),
            ("law ok(x) assuming p(x) = true fn bad(x) = x + 1", "E30"),
            ("fn bad(x) ens p(out) = x", "E99"),
            ("fn bad(x) assuming p(x) = x", "E99"),
            ("fn bad(x) = if false { if p(x) { 0 } else { 1 } } else { x }", "E99"),
            ("def hidden(x):bool = p(x)", "E99"),
            ("law bad(x) assuming x>0 = true", "E99"),
            ("law bad(x) req p(x) = x>0", "E99"),
            ("law bad(x) assuming p(x) = p(x)", "E99"),
        ]
        for text, error in cases:
            with self.subTest(text=text):
                self.source.write_text(base+text)
                self.invoke("assumptions", code=error)

    def test_checked_publication(self):
        self.lock.write_bytes(self.invoke("assumptions"))
        symbols = list(map(json.loads, self.invoke("symbols", "--policy", self.lock).splitlines()))
        rows = [r for r in symbols if r["kind"] == "axiom"]
        self.assertEqual([r["name"] for r in rows], ["nonnegative", "digit"])
        self.assertTrue(all(r["type"] == "bool" and r["offset"] is None for r in rows))
        script = self.invoke("smt", "--policy", self.lock)
        answers = subprocess.run([ROOT/".venv/bin/z3", "-in"], input=script, capture_output=True,
                                 timeout=10, check=True).stdout.splitlines()
        # A witness per declaration and condition. Mathematical calls also
        # require refutations for all machine-parameter range checks.
        self.assertEqual(answers, (b"sat unsat sat unsat sat unsat unsat "
                                   b"unsat sat unsat unsat unsat unsat unsat").split())
        for term in (b"nonnegative", b"digit"):
            self.assertIn(b"(define-fun Fv_" + term, script)
            self.assertNotIn(b"(declare-fun Fv_" + term, script)

    def test_unreachable_and_contextual_names(self):
        self.source.write_text("fn axiom(x)=x def assuming(x)=x axiom test(x)=axiom(x)==x "
                               "axiom other(x)=x==0 law ok(x) assuming test(x) || "
                               "(false && other(x)) = assuming(x)==x")
        rows = json.loads(self.invoke("assumptions"))["declarations"]
        self.assertEqual(rows[-1]["direct"], ["test", "other"])
        self.assertEqual(rows[-1]["closure"], ["test", "other"])

    def test_lean(self):
        groups = {"propext, Quot.sound": "record_bit duplicate identity_bit direct inherited accumulatedClosure",
                  "propext": "complete justified exactClosure hidden", "": "noSelf witness"}
        expected = {n: value for value, names in groups.items() for n in names.split()}
        model = (ROOT/"proofs/Assumptions.lean").read_text()
        self.assertCountEqual(re.findall(r"^theorem (\w+)", model, re.M), expected.keys())
        path = self.work/"Check.lean"
        keys = ("premise_use", "premise_forbidden", "premise_context", "current")
        claims = []
        for compiler in ("kern", "kern-cross"):
            region, actual = load_region(ROOT/compiler, keys, 46)
            addresses = " ".join(str(n) for n in region["symbols"].values())
            layout = f"Assumptions.routine {addresses}"
            claims.append(f"example : {layout} = {list(actual)} := by rfl")
            # Context test, rejection branch, current pointer, field offsets
            # and the final return must each be independently observable.
            for index in range(len(actual)):
                altered = bytearray(actual)
                altered[index] ^= 1
                claims.append(f"example : {layout} ≠ {list(altered)} := by decide")
        path.write_text(model + "\n".join(claims) + "\n" +
                        "".join(f"#print axioms Assumptions.{n}\n" for n in expected))
        lean = Path(shutil.which("lean")).resolve()
        lines = run(self.work, lean, "-j1", "-DwarningAsError=true", "-o",
                    "Check.olean", "Check.lean").stdout.decode().splitlines()
        replay = run(self.work, lean.with_name("leanchecker"), "-v", "Check")
        self.assertIn(b"replaying Check", replay.stdout + replay.stderr)
        for name, names in expected.items():
            suffix = f"depends on axioms: [{names}]" if names else "does not depend on any axioms"
            self.assertIn(f"'Assumptions.{name}' {suffix}", lines)


if __name__ == "__main__":
    unittest.main()
