"""Controls for recursive search, its compiler handoff and the independent promotion gate."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
import unittest

from evaluation.recursive import compiler, loop, search, study, tasks
from synthesis import data as kn, graph as g, lab

X, Y, Z = (("arg", i) for i in range(3))


class Recursive(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_policy_is_data_only(self):
        original = loop.Policy(g.make("add", X, Z), ("mul", "neg"))
        path = self.root / "policy.kn"
        path.write_text(original.encode())
        self.assertEqual(original, loop.Policy.read(path))
        for invalid in ("2 2 2", "1 10", "1 -1", "1 999", "2 8 9"):
            path.write_text(g.encode(X, 3) + kn.vector("operators", invalid.split()))
            with self.assertRaises(ValueError):
                loop.Policy.read(path)
        path.write_text(original.encode() + "fn main() = 1\n")
        with self.assertRaises(ValueError):
            loop.Policy.read(path)

    def test_self_application_changes_the_shortlist(self):
        score = search.compile_rule(self.root / "program", X, kn.KERN)
        opts = ("mul", "abs", "neg")
        fixed, _ = search.successors(X, lambda _: 0, opts, {X})
        recursive, moved = search.successors(X, score, opts, {X})
        self.assertGreater(moved, 0)
        self.assertNotEqual([x for _, x in fixed], [x for _, x in recursive])
        for rank, node in recursive:
            self.assertEqual(rank, search.features(node, 3)[0])

    def test_compression_requires_exact_agreement(self):
        values = bytes((3, 7, 7, 7)) * 16
        self.assertEqual(compiler.compress(values, (0, 1, 1, 1)), bytes((3, 7)) * 16)
        for bad in ((0, 0, 1, 1), (0, 1, 1, 0), (1, 1, 1, 1), (2, 0, 1, 1)):
            with self.assertRaises(ValueError):
                compiler.compress(values, bad)
        with self.assertRaises(ValueError):
            compiler.compress(values[:-1] + b"\0", (0, 1, 1, 1))

    def test_reject_lost_proof_even_if_count_grows(self):
        def report(old, new):
            return kn.table("trials", ("method", "task", "seed", "proved", "charged"),
                            [(m, t, 7, passed, 2 if passed else 128)
                             for m, group in enumerate((old, new)) for t, passed in enumerate(group)])
        old = [1, 0, 0]
        for new, approved in (([1, 1, 0], 1), ([0, 1, 1], 0), (old, 0)):
            self.assertEqual(study.gate(self.root, report(old, new), 0, 1)[-1], approved)
        with self.assertRaises(ValueError):
            study.gate(self.root, report(old, [1]), 0, 1)

    def test_confirmation_veto(self):
        def decision(a, b, c):
            return kn.table("gate", ("prior", "candidate", "passed"), [(0, 1, a), (1, 5, b), (2, 5, c)])
        ok = decision(1, 1, 1)
        self.assertEqual(study.select([ok, ok]), 5)
        self.assertEqual(study.select([ok, decision(1, 0, 1)]), 1)
        self.assertEqual(study.select([decision(1, 1, 0), ok]), 1)
        self.assertEqual(study.select([ok, decision(0, 1, 1)]), 0)
        with self.assertRaises(ValueError):
            study.select([ok])

    def test_saved_results(self):
        evidence = study.HERE / "evidence"
        reports = [(evidence / f"{key}.kn").read_text() for key in ("transfer", "confirmation")]
        for report, seeds in zip(reports, (tasks.TEST, tasks.REPEAT), strict=True):
            data = kn.load(report.encode())
            for method in study.METHODS:
                path = evidence / (method + ".kn")
                self.assertIn(lab.fingerprint(method, path.read_bytes()), report)
                loop.Policy.read(path)
            for entry in data["transfer"]:
                trials = [r for r in data["trials"] if r["method"] == entry["method"]]
                self.assertEqual([(r["task"], r["seed"]) for r in trials],
                                 [(i, s) for i in range(8) for s in seeds])
                for key in ("proved", "charged", "attempts", "evaluated", "planned", "checks", "repairs"):
                    self.assertEqual(entry[key], sum(r[key] for r in trials))
            for row in data["gate"]:
                self.assertEqual(study.gate(self.root, report, row["prior"], row["candidate"])[2],
                                 row["passed"])
        self.assertEqual(study.select(reports), 1)
        self.assertEqual(kn.single(kn.load(reports[0].encode()), "recommendation")["method"], 1)

    def test_training_examples_are_not_proofs(self):
        worker = g.build(self.root)
        problem = (1, "max(x,-x)", abs)
        folder = self.root / "wrong"
        winner, counts = search.solve(folder, worker, [(2, 2), (5, 5)], tasks.spec(problem),
                                      1, None, (), 1)
        self.assertIsNone(winner)
        self.assertEqual(counts[-1], 1)
        self.assertFalse((folder / "winner.kn").exists())

    def test_apply(self):
        policy = self.root / "policy.kn"
        policy.write_text(loop.Policy(X, ("mul", "abs", "neg")).encode())
        examples = Path("examples/synthesis")
        out = self.root / "out"
        subprocess.run([sys.executable, "-B", "-m", "evaluation.recursive", "apply",
                        examples / "distance.train.kn", "--spec", examples / "distance.spec.kn",
                        "--policy", policy, "-o", out], capture_output=True, check=True, timeout=30)
        self.assertEqual(kn.run(out / "winner", "-9", "4"), b"13\n")


if __name__ == "__main__":
    unittest.main()
