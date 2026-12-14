"""Independent numeric oracles, archive invariants and publication gates."""

import math
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import unittest

from synthesis import cli, data as kn
from synthesis.encoding import ARITY, Program
from synthesis.legacy import packet, real

ROOT = Path(__file__).resolve().parents[1]
KERN = ROOT / "kern"
CROSS = ROOT / "kern-cross"
EXAMPLES = ROOT / "examples/synthesis"
TRAIN = EXAMPLES / "distance.train.kn"
TEST = EXAMPLES / "distance.test.kn"
RULE = EXAMPLES / "distance.spec.kn"


def scalar(tokens, args):
    registers = [args[i % len(args)] for i in range(8)]
    for word in tokens:
        opcode, dst, a, b, c = word >> 12, word >> 9 & 7, word >> 6 & 7, word >> 3 & 7, word & 7
        x, y, z = registers[a], registers[b], registers[c]
        quotient = math.trunc(x/y) if y else 0
        value = (x, (word & 511)-256, x+y, x-y, x*y, quotient, min(x, y), max(x, y),
                 abs(x), -x, int(x > y), int(x == y), y if x else z, x*x,
                 x-quotient*y if y else 0, (x > 0)-(x < 0))[opcode]
        registers[dst] = max(-1000000, min(1000000, value))
    return registers[0]


class Synthesis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.work = Path(cls.temp.name)
        cls.engine, _ = cli.build_engine(cls.work, None)
        for name in ("engine", "legacy"):
            path = ROOT / f"synthesis/{name}.kn"
            cli.run(CROSS, "build", path, "--target", "aarch64", "--io", "--opt",
                    "-o", cls.work / f"{name}.arm")
        cli.run(KERN, "build", ROOT / "synthesis/legacy.kn", "--io", "--opt",
                "-o", cls.work / "legacy")

    def call(self, *args, status=0):
        result = subprocess.run([KERN, "synth", *args], capture_output=True,
                                cwd=self.work, timeout=30)
        self.assertEqual(result.returncode, status, (args, result.stdout[:400], result.stderr))
        self.assertNotIn(b"Traceback", result.stderr)
        return result.stdout if result.stdout else result.stderr

    def search(self, output, *options, status=0):
        raw = self.call("search", TRAIN, "-o", output, *options, status=status)
        self.assertEqual(raw, (self.work/output/"run.kn").read_bytes())
        data = kn.load(raw)
        return {k: v[0] if isinstance(v, list) else v for k, v in data.items()}

    def test_proved_winner_and_seed(self):
        report = self.search("full", "--spec", RULE, "--holdout", TEST)
        self.assertTrue(report["result"]["proof"])
        self.assertEqual(report["holdout"]["mismatches"], 0)
        self.assertEqual(report["train"]["loss"], 0)
        stats = report["counters"]
        self.assertEqual(stats["attempts"], stats["evaluations"]+stats["duplicates"])
        for key in ("mutations", "crossovers", "immigrants", "duplicates"):
            self.assertGreater(stats[key], 0)
        winner = self.work / "full/winner"
        self.assertEqual(cli.run(winner, "-8", "5"), b"13\n")
        self.assertEqual(cli.run(winner, str(-(2**63)), "5"), b"0\n")
        tokens = (winner.parent/"tokens.kn").read_bytes()
        self.assertEqual(self.call("decode", "full/tokens.kn"), winner.with_suffix(".kn").read_bytes())
        self.assertEqual(self.call("encode", "full/winner.kn"), tokens)
        self.assertEqual(kn.load(tokens)["kgp1"], report["kgp1"])
        binary = self.call("encode", "full/tokens.kn", "--binary")
        self.assertEqual(binary, self.call("encode", "full/winner.kn", "--binary"))
        (self.work/"program.kgp").write_bytes(binary)
        self.assertEqual(self.call("decode", "program.kgp"), winner.with_suffix(".kn").read_bytes())
        seed = self.search("seed", "--start", "program.kgp", "--budget", "2")
        self.assertEqual(seed["program_sha256"], report["program_sha256"])

    def test_resume_matches_entire_archive(self):
        self.search("prefix", "--budget", "201", "--approximate")
        self.search("direct", "--budget", "5000")
        self.search("resumed", "--resume", "prefix/checkpoint.kn", "--budget", "5000")
        for file in ("checkpoint.kn", "run.kn", "winner", "tokens.kn", "winner.kn"):
            self.assertEqual((self.work/"direct"/file).read_bytes(), (self.work/"resumed"/file).read_bytes())
        for option in (["--metric", "squared"], ["--length", "11"], ["--seed", "2"], ["--random"]):
            error = self.call("search", TRAIN, "--resume", "prefix/checkpoint.kn",
                              *option, "-o", "bad", status=1)
            self.assertIn(b"protocol mismatch", error)
        record = (self.work/"prefix/checkpoint.kn").read_bytes()
        (self.work/"damaged").write_bytes(record.replace(b"elite0", b"elite1"))
        self.assertIn(b"checksum", self.call("search", TRAIN, "--resume", "damaged",
                                             "-o", "bad", status=1))

    def test_holdout_never_selects(self):
        (self.work/"wrong").write_text(kn.table("samples", ("x", "y", "distance"), [(57, 57, 1)]))
        denied = self.search("denied", "--holdout", "wrong", status=1)
        ok = self.search("accepted", "--holdout", TEST)
        self.assertEqual(denied["holdout"]["mismatches"], 1)
        self.assertEqual(ok["kgp1"], denied["kgp1"])
        self.assertEqual((self.work/"denied/checkpoint.kn").read_bytes(),
                         (self.work/"accepted/checkpoint.kn").read_bytes())
        self.assertEqual(sorted(p.name for p in (self.work/"denied").iterdir()),
                         ["checkpoint.kn", "run.kn"])
        self.assertIn(b"overlap", self.call("search", TRAIN, "--holdout", TRAIN,
                                            "-o", "leak", status=1))

    def test_rejections(self):
        self.assertFalse(self.search("miss", "--budget", "1", status=1)["result"]["accepted"])
        (self.work/"reject.kn").write_text("spec(a,b)=out==max(a,b)\n")
        failure = self.search("unproved", "--approximate", "--spec", "reject.kn", status=1)
        self.assertFalse(failure["result"]["proof"])
        self.assertFalse((self.work/"unproved/winner.kn").exists())
        self.assertIn(b"exists", self.call("search", TRAIN, "-o", "unproved", status=1))
        for text in ("", "1 2\n1 3\n", "1 1\n1 2 1\n", "1000001 1\n", "NaN 0\n"):
            (self.work/"badrows").write_text("table samples {\nx y\n"+text+"}\n")
            self.call("search", "badrows", "-o", "bad", status=1)
            self.assertFalse((self.work/"bad").exists())

    def test_user_loss_and_control(self):
        rows = cli.examples(TRAIN)
        for metric, f in (("absolute", abs), ("squared", lambda x: x*x),
                          ("mismatch", lambda x: int(x != 0))):
            report = self.search(metric, "--budget", "1", "--metric", metric, "--approximate")
            self.assertEqual(report["train"]["loss"], sum(f(x-z) for x, _, z in rows))
        custom = self.search("custom", "--loss", EXAMPLES/"penalty.kn", "--budget", "1", "--approximate")
        self.assertEqual(custom["train"]["loss"], sum(2 if x<z else int(x!=z) for x, _, z in rows))
        (self.work/"negative.kn").write_text("fn loss(x,y)=if x==y {-1} else {-2}\n")
        self.assertIn(b"loss out of range", self.call("search", TRAIN, "-o", "invalid",
                                                      "--loss", "negative.kn", status=1))
        random_run = self.search("random", "--random", "--approximate")
        self.assertEqual(random_run["counters"]["immigrants"], 9999)
        self.assertEqual(random_run["counters"]["mutations"], 0)

    def test_codec_rejects_damage(self):
        for data in (b"", b"KGP2\1\0", b"KGP1\0\0", b"KGP1\1\1", b"KGP1\1\0\0",
                     b"KGP1\1\1\0\2", b"KGP1\1\1\1\0", b"KGP1\1\31" + bytes(50)):
            with self.assertRaises(ValueError):
                Program.unpack(data)
        damaged = Program(1, (0,)).source().replace("let r0 = x0", "let r0 = 1")
        with self.assertRaises(ValueError):
            Program.parse(damaged)

    def test_decoder_and_both_executors(self):
        rng = random.Random(17)
        rows = [(0, 0, -7, 1), (-7, 2, 0, 1), (7, -2, 1, 1), (1000000, -1000000, 3, 1)]
        programs = [(), (4096,), (4607,), (4096+512+256, 12*4096+64+16+3)]
        for op, n in enumerate(ARITY):
            programs.append((op*4096 + (8 if n > 1 else 0) + (2 if n > 2 else 0),))
        for _ in range(24):
            tokens = []
            for _ in range(6):
                op = rng.choice((2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15))
                t = op*4096 + (8*rng.randrange(8) if ARITY[op] > 1 else 0)
                tokens.append(t + (rng.randrange(8) if op == 12 else 0))
            programs.append(tuple(tokens))
        for tokens in programs:
            program = Program(3, tokens)
            self.assertEqual(program, Program.parse(program.source()))
            self.assertEqual(program, Program.unpack(program.binary()))
            predicted = [scalar(tokens, row[:-1]) for row in rows]
            packet_words = [3, len(rows), 24, 0, 2, 0, 1,
                            *(x+1000000 for row in rows for x in row), *cli.genome(program)]
            request = struct.pack(f"<{len(packet_words)}Q", *packet_words)
            actual = cli.run(self.engine, data=request)
            self.assertEqual(list(map(int, actual.split()))[1:], predicted)
            self.assertEqual(cli.run("qemu-aarch64-static", self.work/"engine.arm", data=request), actual)
            candidate = self.work/"test.kn"
            candidate.write_text(program.source())
            app = self.work/"app"
            cli.run(KERN, "build", candidate, "-o", app)
            for row, want in zip(rows, predicted):
                self.assertEqual(int(cli.run(app, *map(str, row[:-1]))), want)

    def test_arm_search(self):
        rows = cli.examples(TRAIN)
        words = [2, len(rows), 12, 10000, 0, 0, 1,
                 *(v+1000000 for row in rows for v in row), 0, 0]
        data = struct.pack(f"<{len(words)}Q", *words)
        self.assertEqual(cli.run(self.engine, data=data),
                         cli.run("qemu-aarch64-static", self.work/"engine.arm", data=data))

    def test_native_data_geometry_and_proofs(self):
        source = (ROOT/"synthesis/engine.kn").read_bytes().split(b"fn loss(", 1)[0]
        pure = self.work/"word.kn"
        pure.write_bytes(source)
        cli.run(KERN, "check", pure, "--laws", EXAMPLES/"word.laws.kn", "--order", "--no-solver")
        report = self.call("search", EXAMPLES/"profile.kn", "--spec", RULE, "--holdout", TEST,
                           "-o", "geometry")
        audit = self.work/"audit.kn"
        audit.write_bytes(report + (EXAMPLES/"audit.kn").read_bytes())
        cli.run(KERN, "build", audit, "-o", self.work/"check")
        self.assertEqual(cli.run(self.work/"check"), b"2\n")
        self.assertEqual(kn.load(report)["kgp1"], kn.load((EXAMPLES/"seed.kn").read_bytes())["kgp1"])
        for file in ("run.kn", "checkpoint.kn", "winner.kn"):
            cli.run(KERN, "check", self.work/"geometry"/file)
        failed = (EXAMPLES/"profile.kn").read_text().replace("==4", "==5")
        (self.work/"invalid.kn").write_text(failed)
        self.call("search", "invalid.kn", "-o", "impossible", status=1)
        self.assertFalse((self.work/"impossible").exists())

    def test_native_data_round_trip(self):
        rows = [(i, -i) for i in range(4096)]
        text = kn.chunks("data", ("x", "expected"), rows)
        self.assertEqual(kn.samples(text.encode()), rows)
        self.assertEqual(kn.samples(b"table samples {\nx y\n1 5\n2 ^\n}\n"), [(1, 5), (2, 5)])
        with self.assertRaises(ValueError):
            kn.load(b"list kgp1 {1} task {proc main(){return 0;}}")
        seeded = self.search("native_seed", "--start", EXAMPLES/"seed.kn", "--budget", "2")
        self.assertEqual(seeded["kgp1"], seeded["initial"])

    def test_float_profiles(self):
        reply = self.call("replay", EXAMPLES/"replay.kn")
        rows = kn.load(reply)["binary64"]
        self.assertEqual([[real(v % 2**64) for v in row.values()] for row in rows],
                         [[-4.5, 7.75], [2, 3]])
        for profile in ("policy", "trading", "classify", "physics"):
            rows = [[-9, 3]+[0]*16]
            programs = [[], [[6, 0, 0, 1, 0]], [[5, 0, 0, 1, 0]], [[0, 0, 0, 0, -17]]]
            batch = packet(profile, programs, rows)
            out = cli.run(self.work/"legacy", data=batch)
            self.assertEqual(cli.run("qemu-aarch64-static", self.work/"legacy.arm", data=batch), out)
            self.assertEqual([real(int(x)) for x in out.split()], [-9, 3 if profile=="physics" else -9, -3, 3])
        results = packet("physics", [[[8, 0, 0, 0, 0]], [[1, 0, 0, 0, 4]],
                                     [[1, 0, 0, 0, 5]], [[7, 0, 0, 0, 0]]], [[30]])
        values = [real(int(x)) for x in cli.run(self.work/"legacy", data=results).split()]
        self.assertEqual(values[0], 1e30)
        self.assertAlmostEqual(values[1], math.log(10))
        self.assertAlmostEqual(values[2], 1/math.log(10))
        self.assertAlmostEqual(values[3], math.log10(30+1e-12))
        for invalid in ([], [[]]*65, [[[0, 1]]], [[[0, 0, 0, 0, .5]]], [[[0]*5]*49]):
            with self.assertRaises(ValueError):
                packet("physics", invalid, [[1]])
