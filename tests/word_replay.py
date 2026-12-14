"""Check the word replay command, including the boundary between Python and Lean."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from evaluation.builds.runner import crc32c
from tools import word_replay as proof

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples"
TARGETS = ("x86_64", "aarch64")
COMMAND = [sys.executable, "-B", "-m", "tools.word_replay"]


def seal(data):
    return data[:-4] + crc32c(data[:-4]).to_bytes(4, "little")


def compile_pair(work, source, spec, name):
    result = []
    for cpu in TARGETS:
        path = work / f"{name}-{cpu}.kpm"
        subprocess.run([ROOT / "kern-cross", "build", str(source).format(cpu=cpu),
                        "--spec", spec, "--module", "--target", cpu, "--order", "--no-solver",
                        "-o", path], check=True, timeout=20)
        result.append(path)
    return result


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        cls.spec = EX / "specs/mask.kn"
        cls.source = cls.spec.read_bytes()
        cls.rule = proof.Specification(cls.source)
        cls.paths = compile_pair(cls.work, EX / "ports/mask-{cpu}.kn", cls.spec, "mask")

    def test_published_proofs(self):
        for name, cert in (("mask", "Mask"), ("vote-bits", "Voter")):
            spec = EX / f"specs/{name}.kn"
            ports = compile_pair(self.work, EX / f"ports/{name}-{{cpu}}.kn", spec, name)
            portable = compile_pair(self.work, EX / f"{name}.kn", spec, name + "-portable")
            for a, b in zip(ports, portable, strict=True):
                self.assertEqual(a.read_bytes(), b.read_bytes())
            output = self.work / f"{cert}.lean"
            process = subprocess.run([*COMMAND, "--spec", spec, "--certificate", output, *ports],
                                     capture_output=True, timeout=60)
            self.assertEqual(process.returncode, 0, process.stderr)
            report = json.loads(process.stdout)
            self.assertTrue(report["verified"])
            self.assertEqual([r["cpu"] for r in report["modules"]], list(TARGETS))
            self.assertEqual(output.read_bytes(), (ROOT / "docs/proofs" / output.name).read_bytes())

    def test_constants_and_stack(self):
        # The rule deliberately uses different operand order. Keep constants
        # on both sides of the signed imm32 and MOVK boundaries.
        masks = [0, -1, 65536, 2147483647, -2147483648, 2147483648,
                 -2147483649, 1 << 40, 1 << 48, -(1 << 63), (1 << 63) - 1]
        body, rule = "x", "x"
        for mask in masks:
            body = f"bxor({mask},{body})"
            rule = f"bxor({rule},{mask})"
        self.check_source("x", body, rule)
        self.check_source("x", "x", "x")
        self.check_source("a,b,c,d,e,f,g", "bxor(bxor(bxor(a,b),bxor(c,d)),bxor(bxor(e,f),g))",
                          "bxor(bxor(bxor(e,f),g),bxor(bxor(d,c),bxor(a,b)))")

    def check_source(self, args, body, rule):
        src, spec = self.work / "func.kn", self.work / "spec.kn"
        src.write_text(f"fn main({args})={body}")
        spec.write_text(f"spec ({args}) = \tout ==\n{rule}\n")
        images = compile_pair(self.work, src, spec, "test")
        report = proof.verify(spec.read_bytes(), [p.read_bytes() for p in images])
        self.assertTrue(report["verified"])

    def test_wrong_result(self):
        for path, before, after in zip(self.paths, ("4809c8", "000001aa"), ("4821c8", "0000018a")):
            original = path.read_bytes()
            changed = seal(original.replace(bytes.fromhex(before), bytes.fromhex(after), 1))
            self.assertNotEqual(original, changed)
            bad = self.work / "wrong.kpm"
            bad.write_bytes(changed)
            subprocess.run([ROOT / "kern", "audit", bad], capture_output=True, check=True, timeout=10)
            output = self.work / "refused.lean"
            result = subprocess.run([*COMMAND, "--spec", self.spec, "--certificate", output,
                                     self.paths[0], bad], capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 1)
            self.assertFalse(output.exists())
            report = json.loads(result.stderr)
            self.assertFalse(report["verified"])
            model = report["model"]
            a, b, m = (model["inputs"][k] for k in ("a", "b", "m"))
            self.assertEqual(model["expected"], b ^ ((a ^ b) & m))
            self.assertEqual(model["decoded"], (a & m) & (b & ~m))
            self.assertNotEqual(model["expected"], model["decoded"])

    def test_kernel_refuses_false_witnesses(self):
        # Bypass the front end. All three hypotheses of certify must be
        # checked in the kernel, including the original specification bytes.
        data = self.paths[0].read_bytes()
        cpu, term = proof.decode(data, self.rule.names)
        bad_bytes = seal(data.replace(bytes.fromhex("4809c8"), bytes.fromhex("4821c8")))
        wrong = b"spec(a,b,m)=out==bit(a,bit(b,m))"
        for image, src, spec, rejected in ((bad_bytes, self.source, self.rule, "packed"),
                                           (data, wrong, self.rule, "describes"),
                                           (data, wrong, proof.Specification(wrong), "agrees")):
            text = proof.certificate(src, spec, [(image, cpu, term)])
            with self.assertRaisesRegex(ValueError, f"(?s)Lean rejected Certificate.*{rejected}.*is false"):
                proof.kernel(text, 1)

    def test_bad_files(self):
        for path in self.paths:
            data = path.read_bytes()
            for pos in (0, 4, 8, 12, 16, 24, 32, len(data)-9, len(data)-8):
                damaged = bytearray(data)
                damaged[pos] ^= 1
                with self.assertRaises(ValueError):
                    proof.decode(seal(bytes(damaged)), self.rule.names)
            for pos in range(len(data)):
                with self.assertRaises(ValueError):
                    proof.decode(data[:pos], self.rule.names)
            with self.assertRaisesRegex(ValueError, "checksum"):
                proof.decode(data[:-1] + bytes([data[-1] ^ 1]), self.rule.names)
        with self.assertRaisesRegex(ValueError, "wrong target"):
            proof.verify(self.source, [self.paths[1].read_bytes()], "x86_64")

    def test_spec_subset(self):
        for text in ("spec(x,x)=out==x", "spec(out)=out==out", "spec(x,)=out==x",
                     "spec(x)=out==b xor(x,x)", "spec(x)=out==unknown", "spec(x)=out==x+0",
                     "spec(x)=out==x || out==0", "spec(x)=out==0xF", "spec(x)=out==00",
                     "spec(x)=out==9223372036854775808", "spec(x)=out==-9223372036854775809",
                     "spec(x)=out==x\x00", "spec(x)=out==" + "bnot(" * 49 + "x" + ")" * 49):
            with self.subTest(source=text), self.assertRaises(ValueError):
                proof.Specification(text.encode())


if __name__ == "__main__":
    unittest.main()
