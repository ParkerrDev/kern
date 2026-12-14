"""Checks for experimental instrumentation, representation, proof gates and resume."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from synthesis import cli
from synthesis import data as kn
from synthesis.encoding import Program
from synthesis.instrument import ENGINE, HERE, build, packet, timed, variant

from .confirm import build_pause, resume
from .profile import FIELDS, analyze, profile
from .repair import prove, wide
from .solve import solve

EXAMPLES = kn.KERN.parent / "examples/synthesis"
DISTANCE = EXAMPLES / "distance.train.kn"


class Breeding(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def test_accounting(self):
        self.assertEqual(variant().encode(), ENGINE.read_bytes())
        report = kn.load(profile(cli.examples(DISTANCE), 0, 1, 10000).encode())
        total = kn.single(report, "totals")
        self.assertEqual(kn.single(report, "settings")["first_fit"], 2540)
        self.assertEqual(report["progress"][-1]["last_lead"], 2899)
        self.assertEqual(report["kgp1"], (2, 12424, 32768))
        self.assertEqual(
            (total["skip"], total["repeat"], total["alias"], total["novel"]), (1578, 1830, 4633, 1959)
        )
        for field in FIELDS:
            self.assertEqual(total[field], sum(row[field] for row in report["operations"]))

    def test_variants(self):
        for p in range(8):
            plain, trace, cut = (
                build(self.work, p),
                build(self.work, p, True),
                build(self.work, p, cut=True),
            )
            for width, length in [(1, 1), (3, 12), (8, 24)]:
                data = [(*range(width), -1), (*range(1, width + 1), 4)]
                request = packet(data, 19, 1000, length=length)
                original, _ = timed(plain, request)
                self.assertEqual(timed(cut, request)[0], original)
                stream, _ = timed(trace, request)
                archive, _, _, ops, _, _ = analyze(stream, 1000, 2, width)
                self.assertEqual(archive, original)
                for index in (8, 9, 10):
                    self.assertEqual(ops[index][FIELDS.index("dead")], 0)
                if p & 1:
                    self.assertGreater(ops[8][0], 0)
                if p & 4:
                    self.assertEqual(ops[10][0], 125)

    def test_arm_and_law(self):
        local = build(self.work, 7, True)
        arm = self.work / "trace.arm"
        kn.run(
            kn.KERN.with_name("kern-cross"),
            "build",
            local.with_suffix(".kn"),
            "--target",
            "aarch64",
            "--io",
            "--opt",
            "-o",
            arm,
        )
        request = packet(cli.examples(DISTANCE), 1, 3000)
        self.assertEqual(kn.run(local, data=request), kn.run("qemu-aarch64-static", arm, data=request))
        kn.run(kn.KERN, "check", HERE / "cut.kn")
        bad = self.work / "bad.kn"
        bad.write_text((HERE / "cut.kn").read_text().replace("partial>=bound", "partial>=bound-1"))
        with self.assertRaises(ValueError):
            kn.run(kn.KERN, "check", bad)

    def test_resume(self):
        request = packet(cli.examples(DISTANCE), 1, 10000)
        for p in (0, 1):
            full = build(self.work, p)
            pause = build_pause(self.work, p)
            reply = kn.run(pause, data=request)
            self.assertLess(int(reply.split()[0]), 10000)
            self.assertEqual(kn.run(full, data=resume(request, reply)), kn.run(full, data=request))

    def test_widening_needs_a_new_proof(self):
        program = Program(3, (4 * 4096 + 8, 2 * 4096 + 16))
        spec = self.work / "spec.kn"
        spec.write_text(
            "spec(x,y,z) = out == if -1000000<=x<=1000000 && -1000000<=y<=1000000 && "
            "-1000000<=z<=1000000 { clamp(x*y+z,-1000000,1000000) } else { 0 }\n"
        )
        old = self.work / "old.kn"
        old.write_text(program.source())
        self.assertEqual(prove(old, spec, [])[0], 0)
        new = self.work / "new.kn"
        new.write_text(wide(program)[0])
        self.assertEqual(prove(new, spec, [(1000000, 1000000, -1000000, 1000000)])[0], 1)
        spec.write_text("spec(x,y,z) = out==x+y-z\n")
        self.assertNotEqual(prove(new, spec, [])[0], 1)

    def test_wide_overflow_is_rejected(self):
        program = Program(1, (13 * 4096, 13 * 4096, 13 * 4096))
        spec = self.work / "spec.kn"
        spec.write_text("spec(x) = out==x\n")
        path = self.work / "overflow.kn"
        path.write_text(wide(program)[0])
        self.assertEqual(prove(path, spec, [])[0], -4)
        self.assertFalse(path.with_suffix(".bin").exists())

    def test_publication(self):
        rule = EXAMPLES / "distance.spec.kn"
        rejected = self.work / "rejected"
        wrong = self.work / "wrong.kn"
        wrong.write_text("table samples {\nx y expected\n57 57 1\n}\n")
        self.assertFalse(solve(DISTANCE, rule, rejected, wrong))
        self.assertFalse((rejected / "winner").exists())
        self.assertFalse((rejected / "winner.kn").exists())
        self.assertTrue(solve(DISTANCE, rule, self.work / "accepted", EXAMPLES / "distance.test.kn"))
        with self.assertRaises(ValueError):
            solve(DISTANCE, rule, self.work / "bad", DISTANCE)
        bad = self.work / "bad.kn"
        bad.write_text("spec(x,y)=out==min(x,y)\n")
        self.assertFalse(solve(DISTANCE, bad, self.work / "failed"))
        self.assertFalse((self.work / "failed/winner").exists())
        self.assertEqual(
            kn.single(kn.load((self.work / "failed/run.kn").read_bytes()), "experiment")["resumed"], 1
        )
