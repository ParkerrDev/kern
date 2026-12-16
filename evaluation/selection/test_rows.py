"""Check the packed row path and scalar reentry against unoptimized tasks."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from .programs import CASES, inputs, metal

INSERT = bytes.fromhex("66 0f 3a 22")


class SelectionRows(unittest.TestCase):
    def check(self, source, data, vector=True, answer=None, emulate=False):
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            src = Path(tmp) / "rows.metl"
            src.write_text(source)
            exe = src.with_suffix("")
            for opt in (False, True):
                cmd = ["./metal", "build", src, "--io", "-o", exe]
                if opt:
                    cmd.append("--opt")
                subprocess.run(cmd, check=True, timeout=10)
                image = exe.read_bytes()
                self.assertEqual(INSERT in image, vector and opt)
                subprocess.run([*cmd, "--map"], check=True, timeout=10)
                self.assertEqual(image, exe.read_bytes())
                runners = [[]]
                if emulate and opt:
                    runners.extend([["qemu-x86_64-static", "-cpu", cpu] for cpu in ("max", "qemu64,-sse4.1")])
                for runner in runners:
                    p = subprocess.run([*runner, exe], input=data, capture_output=True, timeout=10)
                    result = (p.returncode, p.stdout, p.stderr)
                    if not opt:
                        self.assertGreaterEqual(p.returncode, 0)
                        if answer is not None:
                            self.assertEqual(result, (0, answer, b""))
                        reference = result
                    else:
                        self.assertEqual(result, reference)
            return reference

    def test_streams(self):
        for case in CASES:
            with self.subTest(case=case.name):
                data, expected = inputs(case, 2, 197)
                self.check(metal(case), data, answer=expected)
                status, output, _ = self.check(metal(case), data[:-1])
                self.assertEqual((status, output), (1, expected[:32768]))

    @unittest.skipUnless(shutil.which("qemu-x86_64-static"), "requires qemu user mode")
    def test_feature_dispatch(self):
        for case in CASES:
            data, expected = inputs(case, 1, 193)
            self.check(metal(case), data, answer=expected, emulate=True)

    def test_edges(self):
        case = CASES[0]
        data, expected = inputs(case, 1, 201)
        for n in range(256, 260):
            source = metal(case, n)
            self.check(source, data[:8*n], answer=expected[:4*n])
            self.check(source.replace("var i = 0", "var i = 3"), data[:8*n],
                       answer=bytes(12) + expected[12:4*n])
        source = metal(case, 256)
        self.check(source.replace("buf input", "buf gap[1]; buf input").replace(
            "while true", "if gap[0] != 0 {return 1;} while true"), data[:2048], answer=expected[:1024])
        for text, length, vector in (
            (source.replace("var i = 0", "var i = -1"), 2048, True),
            (source.replace("output[1024]", "output[1023]"), 2048, False),
            (source.replace("input[2048]", "input[2047]"), 2047, False),
        ):
            status, output, _ = self.check(text.replace("var i =", "byte(1,65); var i ="),
                                           data[:length], vector)
            self.assertNotEqual(status, 0)
            self.assertEqual(output, b"A")

    def test_rejection(self):
        source = metal(CASES[0], 256)
        data = inputs(CASES[0], 1, 221)[0][:2048]
        for old, new in (
            ("min(a,b)", "min(min(a,b),4294967295)+1"),
            ("min(a,b)", "min(a,b)/2"),
            ("min(a,b)", "if a<b {a} else {min(b,7)}"),
            ("p+4", "p+3"),
            ("8*i", "7*i"),
            ("4*i", "3*i"),
            ("i+1", "i+2"),
            ("store32(output", "store32(input"),
            ("i = i+1", "byte(1,65); i = i+1"),
        ):
            with self.subTest(change=new):
                self.check(source.replace(old, new), data, False)
