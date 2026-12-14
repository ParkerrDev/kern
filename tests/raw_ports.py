"""Rebuild two native ports, prove their body model, then compare executable results."""
from pathlib import Path
from random import Random
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 1 << 63
PORTS = {"x86_64": ("raw.kn", []), "aarch64": ("raw-arm.kn", ["qemu-aarch64-static"])}


def invoke(args, cwd, status=0):
    p = subprocess.run(args, cwd=cwd, timeout=60, capture_output=True)
    if p.returncode != status:
        raise AssertionError((args, p.returncode, p.stdout[:350], p.stderr[:350]))
    return p


def cases():
    rng = Random(261213)
    for boundary in (-LIMIT, -LIMIT//2, 0, LIMIT//2, LIMIT):
        for delta in range(-2, 3):
            if -LIMIT <= boundary+delta < LIMIT:
                yield boundary+delta
    for _ in range(128):
        yield rng.randrange(-LIMIT, LIMIT)


class RawPorts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.work = Path(temp.name)
        cls.build = cls.work / "build"
        cls.build.mkdir()
        cls.proof = ["lean", "-j1", "-DwarningAsError=true", ROOT / "proofs/RawPorts.lean"]
        for arch, (source, _) in PORTS.items():
            compiler = [ROOT / "kern-cross", "build"]
            raw = cls.build / f"raw-{arch}"
            program = ROOT / "examples" / source
            result = invoke([*compiler, program, "--target", arch, "--raw", "-o", raw], cls.work)
            if b"outside verification" not in result.stderr:
                raise AssertionError("raw verification warning missing")
            invoke([ROOT / "kern", "audit", raw], cls.work)
            safe = cls.build / f"odd-{arch}"
            laws = ROOT / "examples/odd.laws.kn"
            invoke([*compiler, ROOT / "examples/odd.kn", "--target", arch, "--strict", "--laws", laws, "-o", safe], cls.work)
            result = invoke([*compiler, program, "--target", arch, "--strict", "--laws", laws, "-o", safe], cls.work, 1)
            if b"E62" not in result.stderr:
                raise AssertionError(result.stderr)

    def test_proof(self):
        p = invoke(self.proof, self.work)
        self.assertIn(b"'RawPorts.ports' depends on axioms: [propext]", p.stdout)
        self.assertIn(b"'RawPorts.correct' depends on axioms: [propext, Classical.choice, Quot.sound]", p.stdout)

    def test_changed_bodies(self):
        # Change double to another valid operation or change the relative
        # call target. Only Lean reads these copies. Never execute them.
        for arch, offset, replacement in [
            ("x86_64", 18, "48 f7 d8"), ("aarch64", 28, "e0 03 00 cb"),
            ("x86_64", 43, "d2"), ("aarch64", 76, "ee"),
        ]:
            with self.subTest(arch=arch, offset=offset):
                path = self.build / f"raw-{arch}"
                original = path.read_bytes()
                data = bytearray(original)
                change = bytes.fromhex(replacement)
                start = 176 + offset
                data[start:start+len(change)] = change
                self.assertNotEqual(data, original)
                try:
                    path.write_bytes(data)
                    p = invoke(self.proof, self.work, 1)
                    self.assertIn(b"decodePair xLayout x86", p.stdout)
                    self.assertIn(b"is false", p.stdout)
                finally:
                    path.write_bytes(original)

    def test_runtime(self):
        for x in cases():
            expected = (2*x+1+LIMIT) % (2*LIMIT) - LIMIT
            for arch, (_, prefix) in PORTS.items():
                for name in ("odd", "raw"):
                    with self.subTest(x=x, arch=arch, name=name):
                        p = invoke([*prefix, self.build / f"{name}-{arch}", str(x)], self.work)
                        self.assertEqual((p.stdout, p.stderr), (f"{expected}\n".encode(), b""))


if __name__ == "__main__":
    unittest.main()
