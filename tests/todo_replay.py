"""Native Todo checks, including resealed changes to machine code and constant data."""
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from native.desktop.build import build, compile_module
from tests.program_replay import alter, binary, seal
from tools import program_replay as proof, todo_replay as todo
from tools.desktop_kits import CPUS
from tools.program_decode import decode

SOURCE = todo.TODO / "view.kn"
SPEC = todo.TODO / "spec.kn"
LAWS = todo.TODO / "interaction.laws.kn"


class Todo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        cls.images = [compile_module(cls.work, SOURCE, SPEC, cpu, ())[0] for cpu in CPUS]

    def test_published(self):
        for cpu in CPUS:
            subprocess.run([todo.ROOT / "kern-cross", "check", SOURCE, "--strict", "--laws",
                            LAWS, "--target", cpu], check=True, timeout=30)
        out = self.work / "queries"
        report = todo.check(out)
        for row, image in zip(report["modules"], self.images, strict=True):
            self.assertEqual(row["sha256"], proof.digest(image))
            self.assertEqual((row["reachable"], row["functions"]), (14, 14))
            self.assertEqual(len(row["queries"]), 10)
            for name, expected in row["queries"].items():
                self.assertEqual(proof.digest((out / name).read_bytes()), expected)

    def test_table_value(self):
        for image in self.images:
            old, new = (struct.pack("<q", x).hex() for x in (2194, 2195))
            with self.assertRaisesRegex(proof.Counterexample, "result") as exc:
                proof.verify(SPEC.read_bytes(), [alter(image, old, new)])
            model = exc.exception.model
            self.assertEqual((model["arg0"], model["arg1"]), (14, 2))

    def test_table_address_and_size(self):
        for image in self.images:
            program = decode(image, 7)
            table = next(i for f in program.functions.values() for i, op in f.code.items()
                         if op[0] == "table" and len(op[1]) == 16)
            if program.cpu == "x86_64":
                # Count, branch, PC-relative displacement and load scale.
                changes = [(2, 1), (6, 1), (16, 1), (23, 64)]
            else:
                # Count, branch, ADR offset, high page, destination and load.
                changes = [(1, 4), (4, 1), (23, 32), (25, 4), (24, 1), (28, 1)]
            for offset, bit in changes:
                changed = bytearray(image)
                changed[table+offset] ^= bit
                with self.subTest(cpu=program.cpu, offset=offset), self.assertRaises(ValueError):
                    decode(seal(bytes(changed)), 7)

    def test_failed_release_preserves_output(self):
        output, laws = self.work / "release", self.work / "wrong.kn"
        output.write_bytes(b"previous")
        laws.write_bytes(b"never first() = main(8,0,-1,1,0,0,0)==0")
        with self.assertRaisesRegex(ValueError, "requires"):
            build(SOURCE, SPEC, output, "x86_64-linux", laws=laws)
        with self.assertRaisesRegex(proof.Counterexample, "never-first"):
            build(SOURCE, SPEC, output, "x86_64-linux", program_proof=True, laws=laws)
        self.assertEqual(output.read_bytes(), b"previous")
        with self.assertRaisesRegex(ValueError, "overwrite"):
            build(SOURCE, SPEC, laws, "x86_64-linux", program_proof=True, laws=laws)


class Logic(unittest.TestCase):
    def test_argument_range_and_short_circuit(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            src, spec = work / "id.kn", work / "spec.kn"
            src.write_bytes(b"fn main(x)=x")
            spec.write_bytes(b"spec(x)=out==x")
            images = [compile_module(work, src, spec, cpu, ())[0] for cpu in CPUS]
            with self.assertRaisesRegex(ValueError, "expected x86 frame"):
                decode(alter(images[0], "488b442408c3", "488b442410c3"), 1)
            claim = b"main(main(x+1))==x+1"
            proof.verify(spec.read_bytes(), images,
                         laws=b"law ok(x)=x==9223372036854775807 || " + claim)
            with self.assertRaisesRegex(proof.Counterexample, "law-wrap") as exc:
                proof.verify(spec.read_bytes(), images, laws=b"law wrap(x)=" + claim)
            self.assertEqual(exc.exception.model, {"arg0": (1 << 63)-1})

    def test_signed_remainder(self):
        for cpu, rem in zip(CPUS, ("489948f7f94889d0", "020cc19a4080019b"), strict=True):
            for x, y, answer in ((7, -3, 1), (-7, 3, -1), (-7, -3, -1), (0, 13, 0)):
                spec = f"spec()={{let value={x}%{y}; out==value && value=={answer}}}"
                proof.verify(spec.encode(), [binary(cpu, x, y, rem)])
            for x, y in ((1, 0), (-(1 << 63), -1)):
                with self.assertRaisesRegex(proof.Counterexample, "safety"):
                    proof.verify(b"spec()=out==0", [binary(cpu, x, y, rem)])

    def test_laws(self):
        module = binary("x86_64", 8, -4, "4801c8")

        def check(laws):
            return proof.verify(b"spec()=out==4", [module], laws=laws)

        check(b"# nested let\nlaw yes(x) req x>0 = {let a=main(); "
              b"a==if x>0 {let b=4; b} else {1/0}} never no()=main()==5")
        for bad in (b"", b"law a(x)=x==x", b"law a()=main(1)==4", b"law a()=main()==4 junk",
                    b"law a(x,x)=main()==4", b"law a()=main()==4 law a()=main()==4",
                    b"law a(x) req x!=x = main()==4", b"never a()=main()==4",
                    b"law a()={let x=main(); let x=4; x==4}", b"law a()=main()==4%0",
                    b"law a()=main()==if true {let b=4; b} else {b}"):
            with self.subTest(laws=bad), self.assertRaises(ValueError):
                check(bad)
        with self.assertRaisesRegex(proof.Counterexample, "law-bad") as exc:
            check(b"law bad(x) req x==5 = main()==x")
        self.assertEqual(exc.exception.model, {"arg0": 5})


if __name__ == "__main__":
    unittest.main()
