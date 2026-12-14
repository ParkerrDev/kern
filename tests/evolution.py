"""Proof, mutation, feedback, learning and independent numerical controls."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from synthesis import breed
from synthesis import data as kn
from synthesis import graph as g

EX = kn.KERN.parent / "examples/synthesis"
DEV = EX / "evolve/development"
X, Y, Z = (("arg", i) for i in range(3))


class Evolution(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)

    def file(self, name, body):
        path = self.work / name
        path.write_text(body)
        return path

    def command(self, name, *args, ok=True, receipt=True):
        out = self.work / name
        proc = subprocess.run(
            [kn.KERN, "synth", *args, "-o", out], capture_output=True, check=False, timeout=45
        )
        self.assertEqual(proc.returncode, 0 if ok else 1, proc.stderr)
        self.assertNotIn(b"Traceback", proc.stderr)
        if not receipt:
            self.assertFalse(out.exists())
            return proc.stderr
        self.assertEqual(proc.stdout, (out / "run.kn").read_bytes())
        data = kn.load(proc.stdout)
        self.assertEqual(kn.single(data, "verdict")["accepted"], int(ok))
        if not ok:
            for suffix in ("winner", "winner.kn", "graph.kn"):
                self.assertFalse((out / suffix).exists())
        return data

    def test_all_operations_and_cache(self):
        exe = g.build(self.work)
        rows = [(-1000000, 1000000, 0, 0), (0, -2, 3, 0), (5, 5, -7, 0)]

        def values(x, y, z, _):
            return (
                x + y,
                x - y,
                x * y,
                min(x, y),
                max(x, y),
                abs(x),
                -x,
                x,
                int(x > y),
                int(x == y),
                y if x > y else z,
            )

        with g.Columns(exe, rows) as col:
            for i, (name, op) in enumerate(g.OPS.items()):
                args = (g.make("gt", X, Y), Y, Z) if name == "choose" else (X, Y)[: len(op.args)]
                node = g.make(name, *args)
                result = tuple(values(*r)[i] for r in rows)
                self.assertEqual(col.get(node), result)
                path = self.file("candidate.kn", g.source(node, 3))
                binary = self.work / "app"
                kn.run(kn.KERN, "build", path, "-o", binary)
                self.assertEqual(result, tuple(int(kn.run(binary, *map(str, r[:-1]))) for r in rows))
            shared = g.make("mul", X, Y)
            root = g.make("add", shared, shared)
            self.assertEqual(col.get(g.make("sat", root))[0], -1000000)
            difference = g.make("sub", X, Y)
            self.assertEqual(col.get(g.make("mul", difference, difference))[0], 4000000000000)
            previous = col.stats["rows"]
            col.get(root)
            self.assertEqual(col.stats["rows"], previous)
            rows.append((4, 8, 0, 0))
            self.assertEqual(col.get(root)[-1], 64)
            self.assertEqual(col.stats["rows"] - previous, 4)
            self.assertEqual(g.source(root, 3).count("*"), 1)
            self.assertEqual(g.decode(g.encode(root, 3).encode(), 3), root)
            self.assertEqual(g.make("mul", X, Y), g.make("mul", Y, X))
            self.assertNotEqual(g.make("sub", X, Y), g.make("sub", Y, X))
            with self.assertRaises(g.Invalid):
                g.bounds(g.make("mul", shared, shared))
            with self.assertRaises(g.Invalid):
                g.make("choose", X, Y, Z)
        bad = self.file("swap.kn", g.rules().replace("step(0,x,y,0)", "step(1,x,y,0)"))
        with self.assertRaises(ValueError):
            kn.run(kn.KERN, "check", bad)

    def test_holes_and_live_edge(self):
        for text in [
            "?bad:bool",
            "add(?v:bool,x)",
            "if ?b:bool { ?b:i64 } else { x }",
            "add(?v:i64,x) task {}",
            "add(?v:i64,unknown)",
            "raw(?x:i64)",
        ]:
            with self.assertRaises(ValueError):
                g.parse("fn main(x) = " + text, 1)
        template, holes = g.parse((EX / "evolve/twice.kn").read_text(), 1)
        self.assertEqual(holes, {"?shared": "i"})
        original = g.fill(template, {"?shared": X})
        changed = breed.replace(original, (1, 2), Y)
        self.assertEqual(original, g.make("sat", g.make("add", X, X)))
        self.assertEqual(changed, g.make("sat", g.make("add", X, Y)))
        report = self.command(
            "choice",
            "evolve",
            DEV / "negative.train.kn",
            "--spec",
            DEV / "negative.spec.kn",
            "--sketch",
            EX / "evolve/choose.kn",
            "--budget",
            "24",
        )
        self.assertEqual(report["checks"][-1]["error"], 0)
        self.assertEqual(kn.run(self.work / "choice/winner", "-1", "20", "30"), b"20\n")

    def test_proof_repair_rescores_every_cell(self):
        policy = self.file("policy.kn", "list evolution { 1 1 }\n")
        args = [
            "evolve",
            DEV / "product_plus.train.kn",
            "--spec",
            DEV / "product_plus.spec.kn",
            "--budget",
            "256",
            "--seed",
            "582",
            "--policy",
            policy,
        ]
        report = self.command("wide", *args)
        stats = kn.single(report, "evolution")
        self.assertEqual([r["error"] for r in report["checks"]], [34, 0])
        self.assertEqual(stats["witnesses"], 1)
        self.assertGreater(stats["reused"], 0)
        self.assertGreater(stats["rescored"], 0)
        self.assertEqual(stats["attempts"], stats["evaluated"] + stats["duplicates"] + stats["invalid"])
        self.assertEqual(stats["evaluated"], stats["novel"] + stats["alias"])
        self.assertEqual(
            kn.run(self.work / "wide/winner", "1000000", "1000000", "-1000000"), b"1000000\n"
        )
        history = kn.load((self.work / "wide/history/part0.kn").read_bytes())["attempts"]
        self.assertEqual(len(history), stats["attempts"])
        self.assertTrue(all(max(r["parent"], r["donor"]) < r["id"] for r in history))
        self.assertEqual(history[-1]["samples"], history[-2]["samples"] + 1)
        again = self.command("same", *args)
        self.assertEqual(again["graph_sha256"], report["graph_sha256"])
        witness = report["refuted"][0]
        table = kn.table(
            "test", ("x", "y", "z", "expected"), [[witness[k] for k in ("x0", "x1", "x2", "expected")]]
        )
        self.command("overlap", *args, "--holdout", self.file("leak.kn", table), ok=False, receipt=False)

    def test_fragment_and_publication_controls(self):
        args = ["evolve", EX / "distance.train.kn", "--spec", EX / "distance.spec.kn"]
        self.command("source", *args, "--sketch", EX / "evolve/distance.kn")
        fragment = self.work / "source"
        used = self.command("used", *args, "--fragment", fragment, "--budget", "3")
        self.assertEqual(used["operations"][7]["proved"], 1)
        bad = self.file("wrong.kn", "table test {\n x y expected\n 67 67 1\n}\n")
        self.command("wrong", *args, "--fragment", fragment, "--holdout", bad, ok=False)
        law = self.file("laws.kn", "law wrong(x,y) = main(x,y)==x\n")
        self.command("law", *args, "--fragment", fragment, "--laws", law, ok=False)
        (fragment / "winner.kn").write_text("fn main(x,y)=x+y\n")
        self.command("tampered", *args, "--fragment", fragment, ok=False, receipt=False)
        ambiguous = self.file("amb.kn", "spec(x) = out==x || out==0\n")
        report = self.command("amb", "evolve", EX / "design/abs.kn", "--spec", ambiguous, ok=False)
        self.assertEqual(report["checks"][0]["error"], 69)
        self.command("miss", *args, "--budget", "1", ok=False)
        self.command(
            "invalid",
            *args,
            "--policy",
            self.file("bad.kn", "list evolution { 1 8 }\n"),
            ok=False,
            receipt=False,
        )

    def test_learn_uses_only_development(self):
        dev = self.work / "tasks"
        dev.mkdir()
        for key in ("train", "spec"):
            name = f"distance.{key}.kn"
            (dev / name).write_bytes((DEV / name).read_bytes())
        (dev / "distance.test.kn").write_text("this file must not be parsed")
        args = ["learn", dev, "--budget", "80", "--seeds", "1"]
        data = self.command("model", *args)
        self.assertEqual(len(data["trials"]), 8)
        self.assertEqual(kn.single(data, "training")["trials"], 8)
        self.assertTrue((self.work / "model/policy.kn").exists())
        first = self.command(
            "learned",
            "evolve",
            dev / "distance.train.kn",
            "--spec",
            EX / "distance.spec.kn",
            "--policy",
            self.work / "model/policy.kn",
            "--full",
            "--budget",
            "90",
        )
        self.assertEqual(kn.single(first, "evolution")["attempts"], 90)
        self.command("empty", *args, "--budget", "1", ok=False)
        self.assertFalse((self.work / "empty/policy.kn").exists())
