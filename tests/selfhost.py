"""Independent controls for the offline optimizers and cross-target publishing gates."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from evaluation.selfhost import artifacts, bootstrap, engine, tune
from synthesis import data as kn, lab, policy
from synthesis.encoding import Program

EX = lab.HERE.parent/"examples/synthesis"
OBJECTIVES = EX/"design"
SPECS = EX.parent/"specs"
CLAMP = EX.parent/"clamp.kn"
DIST = EX/"distance.spec.kn"
TOKENS = lab.HERE.parent/".venv/bin/python"


class Experiments(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.program = self.work/"original.kn"
        self.program.write_text(Program(2, (12424, 32768)).source())

    def command(self, name, *args, success=True, receipt=True):
        destination = self.work/name
        p = subprocess.run([kn.KERN, "synth", *args, "-o", destination],
                           capture_output=True, timeout=60)
        self.assertEqual(p.returncode, int(not success), p.stderr)
        self.assertNotIn(b"Traceback", p.stderr)
        if receipt:
            self.assertEqual(p.stdout, (destination/"run.kn").read_bytes())
            report = kn.load(p.stdout)
            if "verdict" in report:
                self.assertEqual(kn.single(report, "verdict")["accepted"], int(success))
            if not success:
                self.assertFalse((destination/"winner.kn").exists())
            return report
        self.assertFalse(destination.exists())
        return p.stderr

    def file(self, name, text):
        path = self.work/name
        path.write_text(text)
        return path

    def test_counterexample_guided_sketch(self):
        report = self.command("fit", "solve", DIST, "--holdout", EX/"distance.test.kn")
        self.assertGreater(len(report["refuted"]), 0)
        for row in report["refuted"]:
            x, y = row["x0"], row["x1"]
            actual = min(abs(x-y), 1000000) if max(abs(x), abs(y)) <= 1000000 else 0
            self.assertNotEqual(actual, row["actual"])
        self.assertEqual(report["trials"][-1]["error"], 0)
        self.assertEqual(report["synthesis"][0]["holdout"], 6)
        self.command("custom", "solve", SPECS/"clamp.kn", "--sketch", OBJECTIVES/"clamp.kn")
        self.command("limited", "solve", DIST, "--budget", "1", success=False)
        self.command("median", "solve", SPECS/"median.kn")

    def test_genetic_feedback(self):
        args = ["refine", OBJECTIVES/"abs.kn", "--spec", OBJECTIVES/"abs.spec.kn",
                "--budget", "64", "--policy", OBJECTIVES/"tuned.kn"]
        report = self.command("genetic", *args)
        self.assertEqual([r["error"] for r in report["rounds"]], [34, 0])
        self.assertEqual([r["samples"] for r in report["rounds"]], [2, 3])
        self.assertLessEqual(sum(r["attempts"] for r in report["rounds"]), 64)
        self.assertIn("max(", (self.work/"genetic/winner.kn").read_text())
        self.command("leak", *args, "--holdout", OBJECTIVES/"abs.kn", success=False, receipt=False)

    def test_ambiguous_and_missing_proof(self):
        spec = self.file("vague.kn", "spec(x) = out==x || out==0\n")
        failed = self.command("ambiguous", "solve", spec, "--budget", "1", success=False)
        self.assertEqual(failed["trials"][0]["error"], 69)
        self.command("missing", "improve", CLAMP, "--spec", self.work/"absent",
                     success=False, receipt=False)
        bad = self.file("bad.kn", "table examples {\n x y\n 9 100\n}\n")
        self.command("blind", "solve", SPECS/"clamp.kn", "--holdout", bad, success=False, receipt=False)

    def test_improvement_and_controls(self):
        wrong = self.file("wrong.kn", "fn main(x,y)=min(x,y)\n")
        args = ["improve", self.program, "--spec", DIST, "--holdout", EX/"distance.test.kn",
                "--proposal", wrong, "--budget", "8"]
        report = self.command("small", *args)
        self.assertEqual(report["trials"][1]["error"], 34)
        self.assertEqual(report["refuted"][0]["id"], 1)
        best = report["decision"][0]["winner"]
        self.assertGreater(best, 1)
        chosen, = [r for r in report["scores"] if r["id"] == best]
        self.assertLess(chosen["cost"], report["scores"][0]["cost"])
        self.assertEqual(report["scores"][0]["tokens"], -1)
        second = self.command("again", *args)
        self.assertEqual(report, second)
        prior = (self.work/"small/run.kn").read_bytes()
        with self.assertRaises(ValueError):
            kn.run(kn.KERN, "synth", *args, "-o", self.work/"small")
        self.assertEqual((self.work/"small/run.kn").read_bytes(), prior)
        self.command("unsound", "improve", wrong, "--spec", DIST, success=False, receipt=False)
        same = self.command("none", "improve", self.program, "--spec", DIST, "--budget", "1")
        self.assertEqual(same["decision"][0]["improved"], 0)
        self.assertEqual((self.work/"none/winner.kn").read_bytes(), self.program.read_bytes())

    def test_objectives(self):
        args = ["improve", self.program, "--spec", DIST, "--budget", "5"]
        self.command("unavailable", *args, "--goal", "tokens", "--tokenizer", "/missing",
                     success=False, receipt=False)
        if not TOKENS.is_file() or subprocess.run([TOKENS, "-I", "-c", "import tiktoken"],
                                                  capture_output=True).returncode:
            self.skipTest("install tiktoken 0.14.0 for token controls")
        report = self.command("cost", *args, "--goal", "custom", "--rank", OBJECTIVES/"rank.kn")
        for s in report["scores"]:
            self.assertGreater(s["tokens"], 0)
            self.assertEqual(s["cost"], s["source"]+2*s["tokens"]+s["x86"]+s["arm"])
        self.assertEqual(lab.frontier([(2, 3), (2, 3), (4, 2), (4, 4)]), [1, 1, 1, 0])

    def test_law_discovery(self):
        result = self.command("laws", "laws", CLAMP)
        self.assertEqual({r["error"] for r in result["hypotheses"]}, {0, 34})
        kn.run(kn.KERN, "check", CLAMP, "--strict", "--laws", self.work/"laws/laws.kn")
        trial = self.work/"laws/trial1.kn"
        with self.assertRaisesRegex(ValueError, "E34"):
            kn.run(kn.KERN, "check", CLAMP, "--strict", "--laws", trial)

    def test_native_design(self):
        artifacts.evaluate(self.work/"product")
        for method in ("genetic", "random"):
            args = ["design", OBJECTIVES/"panel.kn", "--method", method, "--budget", "128"]
            first = self.command(method, *args)
            again = self.command(method+"2", *args)
            self.assertEqual(first, again)
            self.assertEqual(first["design"][0]["winner"], 4)
            self.assertTrue(all(0 <= r["id"] < 12 for r in first["trials"]))
        impossible = self.file("none.kn", "fn count()=2\nfn feasible(i)=int(i<0)\nfn cost(i)=i\n")
        result = self.command("nothing", "design", impossible, success=False)
        self.assertEqual(result["design"][0]["winner"], -1)
        bad = self.file("unsafe.kn", 'task { proc main() { fail("unreachable"); return 0; } }\n')
        self.command("unsafe", "design", bad, success=False, receipt=False)

    def test_benchmark(self):
        args = ["benchmark", self.program, "--against", self.program, "--spec", DIST,
                "--budget", "4", "--blocks", "4"]
        result = self.command("measured", *args, "--cases", EX/"distance.train.kn")
        self.assertEqual(result["benchmark"][0]["calls"], 40)
        self.assertEqual([r["id"] for r in result["samples"]], [0, 1, 1, 0]*2)
        bad = self.file("invalid.kn", "table cases {\n x y z\n 1 1 1\n}\n")
        self.command("invalid", *args, "--cases", bad, success=False, receipt=False)

    def test_engine_and_protocol(self):
        base = tune.SOURCE.read_text()
        settings = OBJECTIVES/"compact.kn"
        source = policy.apply(base.encode(), settings).decode()
        engine.probe(source, self.work)
        request = tune.packet(kn.samples((EX/"distance.train.kn").read_bytes()), 10000, 1)
        reference = None
        for text in (base, source):
            path = self.file("engine.kn", text)
            pair = lab.compile_pair(path, self.work, "--io", "--opt")
            actual = lab.exercise(pair, data=request)
            if reference is not None:
                self.assertEqual(reference, actual)
            reference = actual
        args = ["search", EX/"distance.train.kn", "--policy", settings]
        self.command("policy", *args, "--spec", DIST)
        self.command("loss", *args, "--metric", "squared", success=False, receipt=False)
        self.command("changed", "search", EX/"distance.train.kn", "--resume",
                     self.work/"policy/checkpoint.kn", "--budget", "20000", success=False, receipt=False)
        wrong = self.file("bad-policy.kn", "list policy { 0 0 1 1 1 0 }\n")
        self.command("bad", "search", EX/"distance.train.kn", "--policy", wrong,
                     success=False, receipt=False)

    def test_bootstrap(self):
        bootstrap.bootstrap(self.work/"bootstrap")


if __name__ == "__main__":
    unittest.main()
