"""Rebuild two native ports, prove their body model, then compare executable results."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from random import Random

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 1 << 63
PORTS = {"x86_64": ("raw.kn", []), "aarch64": ("raw-arm.kn", ["qemu-aarch64-static"])}
WORDS = {
    "x86_64": (("inc rax", "48 ff c0"), ("dec rax", "48 ff c8"),
               ("neg rax", "48 f7 d8"), ("add rax, rax", "48 01 c0")),
    "aarch64": (("add x0, x0, #1", "00 04 00 91"), ("sub x0, x0, #1", "00 04 00 d1"),
                ("neg x0, x0", "e0 03 00 cb"), ("add x0, x0, x0", "00 00 00 8b")),
}


def invoke(args, cwd, status=0):
    p = subprocess.run(args, cwd=cwd, timeout=60, capture_output=True, check=False)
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
            port = ROOT / f"examples/ports/odd-{arch}.kn"
            checked = cls.build / f"port-{arch}"
            cmd = [*compiler, port, "--target", arch, "--strict", "--laws", laws, "-o", checked]
            if invoke(cmd, cls.work).stderr:
                raise AssertionError("unexpected warning in a checked port")
            invoke([ROOT / "kern", "audit", checked], cls.work)
            formatted = cls.work / "formatted.kn"
            formatted.write_bytes(invoke([ROOT / "build/kernfmt", port], cls.work).stdout)
            invoke([*compiler, formatted, *cmd[3:-1], safe.with_suffix(".fmt")], cls.work)
            if safe.with_suffix(".fmt").read_bytes() != checked.read_bytes():
                raise AssertionError("formatter changed checked instruction bytes")
            images = []
            for kind, index in (("asm", 0), ("bytes", 1)):
                src = cls.work / "words.kn"
                src.write_text("".join(f'fn f{i}(x:i32)={kind}.checked(x) "{word[index]}"\n'
                                       for i, word in enumerate(WORDS[arch])) + "fn main(x)=x\n")
                out = cls.build / f"checked-{arch}"
                invoke([*compiler, src, "--target", arch, "--no-solver", "-o", out], cls.work)
                images.append(out.read_bytes())
            if images[0] != images[1]:
                raise AssertionError("mnemonics and machine bytes produced different images")
            result = invoke([*compiler, program, "--target", arch, "--strict", "--laws", laws, "-o", safe], cls.work, 1)
            if b"E62" not in result.stderr:
                raise AssertionError(result.stderr)

    def test_proof(self):
        p = invoke(self.proof, self.work)
        self.assertIn(b"'RawPorts.ports' depends on axioms: [propext]", p.stdout)
        self.assertIn(b"'RawPorts.correct' depends on axioms: [propext, Classical.choice, Quot.sound]", p.stdout)
        self.assertIn(b"'RawPorts.checkedPorts' depends on axioms: [propext]", p.stdout)
        self.assertIn(b"'RawPorts.exactResult' depends on axioms: [propext, Quot.sound]", p.stdout)

    def test_checked_guards(self):
        src = self.work / "input.kn"
        out = self.work / "unchanged"
        out.write_bytes(b"original")
        for arch, ops in WORDS.items():
            def compile_body(text, status, arch=arch):
                src.write_text(text)
                return invoke([ROOT / "kern-cross", "build", src, "--target", arch,
                               "-o", out], self.work, status).stderr

            for i, (mnemonic, encoded) in enumerate(ops):
                error = compile_body(f'fn main(x)=asm.checked(x) "{mnemonic}"', 1)
                self.assertIn(b"E30", error)
                expr = ("x+1", "x-1", "0-x", "x+x")[i]
                good = f'fn f(x:i32)=bytes.checked(x) "{encoded}"\nfn main()=f(7)\n'
                src.write_text(good + f"law exact(x:i32)=f(x)=={expr}")
                invoke([ROOT / "kern-cross", "check", src, "--target", arch], self.work)
                self.assertIn(b"E34", compile_body(good+"law wrong()=main()==99", 1))
                self.assertIn(b"E62", compile_body(f'law hidden()=bytes.checked(0) "{encoded}"==0', 1))
                self.assertIn(b"E10", compile_body(f'fn main()=bytes.checked(true) "{encoded}"', 1))
            for spelling in ('asm.checked(0) "nop"', 'asm.checked(0) "unknown"',
                             'bytes.checked(0) "90"', 'bytes.checked(0) "1f2003d5"',
                             'bytes.checked(0) "48ff"', 'bytes.checked(0) "48ffcg"',
                             f'bytes.checked(0) "{ops[0][1]} {ops[1][1]}"'):
                err = compile_body(f"fn main()={spelling}", 1)
                self.assertRegex(err, b"E(59|61|64)")
            self.assertEqual(out.read_bytes(), b"original")

    def test_checked_bit_changes(self):
        # A bit flip can turn increment into decrement. Only another exact
        # whitelisted operation may pass decoding. Never run these variants.
        src = self.work / "changed.kn"
        for arch, ops in WORDS.items():
            allowed = {bytes.fromhex(encoded) for _, encoded in ops}
            invert = bytes.fromhex("48f7d0" if arch == "x86_64" else "e00320aa")
            allowed.add(invert)
            for original in allowed:
                for bit in range(8*len(original)):
                    changed = bytearray(original)
                    changed[bit//8] ^= 1 << (bit%8)
                    src.write_text(f'fn main()=bytes.checked(3) "{changed.hex()}"')
                    p = invoke([ROOT / "kern-cross", "check", src, "--target", arch, "--no-solver"],
                               self.work, int(bytes(changed) not in allowed))
                    if p.returncode:
                        # One bit turns doubling into addition with a missing operand.
                        add = "4801c8" if arch == "x86_64" else "0000018b"
                        self.assertIn(b"E23" if changed.hex() == add else b"E59", p.stderr)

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
                for name in ("odd", "raw", "port"):
                    with self.subTest(x=x, arch=arch, name=name):
                        p = invoke([*prefix, self.build / f"{name}-{arch}", str(x)], self.work)
                        self.assertEqual((p.stdout, p.stderr), (f"{expected}\n".encode(), b""))


if __name__ == "__main__":
    unittest.main()
