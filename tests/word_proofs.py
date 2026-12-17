"""Recheck word identities, complete leaf frames and native answers on both CPUs."""
import itertools
import json
import os
import random
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples"
LOCAL = ("--order", "--no-solver")
LIMIT = 1 << 63
PORTS = {"x86_64": (), "aarch64": ("qemu-aarch64-static",)}
OPS = {
    "x86_64": (("and rax, rcx", "4821c8"), ("or rax, rcx", "4809c8"),
               ("xor rax, rcx", "4831c8"), ("not rax", "48f7d0")),
    "aarch64": (("and x0, x0, x1", "0000018a"), ("orr x0, x0, x1", "000001aa"),
                ("eor x0, x0, x1", "000001ca"), ("mvn x0, x0", "e00320aa")),
}
PAIRS = {
    "x86_64": (("add rax, rcx", "4801c8"), ("sub rax, rcx", "4829c8"),
               ("imul rax, rcx", "480fafc1")),
    "aarch64": (("add x0, x0, x1", "0000018b"), ("sub x0, x0, x1", "000001cb"),
                ("mul x0, x0, x1", "007c019b")),
}
NAMES = ("bit", "bor", "bxor", "bnot")


def invoke(cwd, *args, status=0, **kwargs):
    result = subprocess.run(args, cwd=cwd, capture_output=True, timeout=30, check=False, **kwargs)
    if result.returncode != status:
        raise AssertionError((args, result.returncode, result.stdout[:300], result.stderr[:300]))
    return result


def answers():
    rng = random.Random(186943)
    for i in range(64):
        mask = 1 << i if i < 63 else -LIMIT
        yield mask, mask, 0
        yield -1, 0, mask
    yield from itertools.product((-LIMIT, LIMIT-1, -1, 0, 1), repeat=3)
    for _ in range(64):
        yield tuple(rng.randrange(-LIMIT, LIMIT) for _ in range(3))


class WordProof(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        cls.src = cls.work / "candidate.kn"
        cls.output = cls.work / "candidate"
        for arch, name in itertools.product(PORTS, ("vote-bits", "mask")):
            out = cls.work / f"{name}-{arch}"
            src = EX / f"{name}.kn"
            spec = EX / "specs" / src.name
            port = EX / "ports" / (out.name + ".kn")
            cls.src.write_bytes(invoke(cls.work, ROOT / "build/kernfmt", port).stdout)
            flags = ("--target", arch, *LOCAL)
            for mode in ((), ("--module",)):
                artifact = out.with_suffix(".kpm") if mode else out
                check = (*flags, *mode, "--spec", spec)
                cls.build(src, check, artifact)
                invoke(cls.work, ROOT / "kern", "audit", artifact)
                for source in (port, cls.src):
                    cls.compare(source, check, artifact)
            if name == "vote-bits":
                laws = (*flags, "--strict", "--laws", EX / "vote-bits.laws.kn")
                for source in (src, port, cls.src):
                    cls.compare(source, laws, out)

    @classmethod
    def build(cls, source, flags, output):
        invoke(cls.work, ROOT / "kern-cross", "build", source, *flags, "-o", output)

    @classmethod
    def compare(cls, source, flags, expected):
        cls.build(source, flags, cls.output)
        if cls.output.read_bytes() != expected.read_bytes():
            raise AssertionError(f"{source} differs from {expected.name}")

    def error(self, source, *args):
        self.src.write_text(source)
        result = invoke(self.work, ROOT / "kern-cross", "--json", "check", self.src,
                        *args, status=1)
        return json.loads(result.stderr)["code"]

    def test_frames_and_lean(self):
        lean = ("lean", "-j1", "-t0", "-DwarningAsError=true")
        result = invoke(ROOT, *lean, "-o", self.work / "WordProof.olean", "proofs/WordProof.lean")
        self.assertIn(b"'Kern.WordProof.sound' depends on axioms: [propext, Classical.choice, Quot.sound]",
                      result.stdout)
        self.assertIn(b"'Kern.WordProof.repair' depends on axioms: [propext, Quot.sound]", result.stdout)
        env = dict(os.environ, LEAN_PATH=str(self.work))
        evidence = invoke(ROOT, *lean, "-o", self.work / "WordWitness.olean",
                          "proofs/WordWitness.lean", env=env)
        for name in ("feasible", "separate", "guarded", "paired", "pick_bits", "cover",
                     "bitmap_cover", "signed_order", "ordered_path", "repeated_difference",
                     "missing_difference",
                     "Branches.complete_scan", "Branches.next_path", "Branches.Formula.checked",
                     "Branches.Formula.checked_conditional", "Branches.Formula.equivalent", "Branches.select_word",
                     "Branches.checked_word", "Branches.peak_byte"):
            expected = f"'Kern.WordProof.{name}' depends on axioms: [propext, Classical.choice, Quot.sound]"
            self.assertIn(expected.encode(), evidence.stdout)
        for name in ("error_mask", "overlap"):
            expected = f"'Kern.WordProof.{name}' depends on axioms: [propext, Quot.sound]"
            self.assertIn(expected.encode(), evidence.stdout)
        checker = Path(shutil.which("lean")).resolve().with_name("leanchecker")
        fields = invoke(ROOT, *lean, "-o", self.work / "WordArithmetic.olean",
                        "proofs/WordArithmetic.lean", env=env)
        self.assertIn(b"'Kern.WordProof.demand_sound' does not depend on any axioms", fields.stdout)
        self.assertIn(b"'Kern.WordProof.audit_sound' depends on axioms: [propext, Quot.sound]",
                      fields.stdout)
        for name in ("fields", "guarded_fields", "replace_bits", "reserve_release"):
            expected = f"'Kern.WordProof.{name}' depends on axioms: [propext, Classical.choice, Quot.sound]"
            self.assertIn(expected.encode(), fields.stdout)
        replay = invoke(self.work, checker, "-v", "WordArithmetic", env=env)
        self.assertIn(b"replaying WordArithmetic", replay.stdout + replay.stderr)
        replay = invoke(self.work, checker, "-v", "WordWitness", env=env)
        self.assertIn(b"replaying WordWitness", replay.stdout + replay.stderr)
        cmd = (*lean, ROOT / "proofs/WordCode.lean")
        check = invoke(self.work, *cmd, "-R", ROOT / "proofs", "-o", "WordCode.olean", env=env)
        self.assertIn(b"'Kern.WordCode.images' depends on axioms: [propext]", check.stdout)
        for arch in PORTS:
            path = self.work / f"vote-bits-{arch}"
            original = path.read_bytes()
            # Change XOR to OR. The proof must reject another whitelisted operation.
            changed = original.replace(bytes.fromhex(OPS[arch][2][1]), bytes.fromhex(OPS[arch][1][1]), 1)
            self.assertNotEqual(changed, original)
            try:
                path.write_bytes(changed)
                self.assertIn(b"false", invoke(self.work, *cmd, status=1, env=env).stdout)
            finally:
                path.write_bytes(original)

        # Reuse WordCode's ELF reader and ABI layouts in the two-input proof.
        for arch in PORTS:
            flags = ("--target", arch, *LOCAL, "--spec", EX / "specs/peak-byte.kn")
            self.build(EX / "peak-byte.kn", flags, self.work / f"peak-byte-{arch}")
        shutil.copyfile(ROOT / "proofs/PeakByte.lean", self.work / "PeakByte.lean")
        peak = (*lean, "PeakByte.lean")
        check = invoke(self.work, *peak, "-o", "PeakByte.olean", env=env)
        self.assertIn(b"'Kern.PeakByte.images' depends on axioms: [propext]", check.stdout)
        self.assertIn(b"'Kern.PeakByte.exact_result' depends on axioms: "
                      b"[propext, Classical.choice, Quot.sound]", check.stdout)
        replay = invoke(self.work, checker, "-v", "PeakByte", env=env)
        self.assertIn(b"replaying PeakByte", replay.stdout + replay.stderr)
        source = (EX / "peak-byte.kn").read_text()
        for arch in PORTS:
            path = self.work / f"peak-byte-{arch}"
            original = path.read_bytes()
            for wrong in (source.replace("max", "min"), source.replace("255", "127", 1)):
                self.src.write_text(wrong)
                try:
                    self.build(self.src, ("--target", arch, "--no-solver"), path)
                    self.assertNotEqual(original, path.read_bytes())
                    self.assertIn(b"false", invoke(self.work, *peak, status=1, env=env).stdout)
                finally:
                    path.write_bytes(original)

        for arch in PORTS:
            flags = ("--target", arch, *LOCAL, "--spec", EX / "specs/flagged-byte.kn")
            self.build(EX / "flagged-byte.kn", flags, self.work / f"flagged-byte-{arch}")
        shutil.copyfile(ROOT / "proofs/FlaggedByte.lean", self.work / "FlaggedByte.lean")
        flagged = (*lean, "FlaggedByte.lean")
        check = invoke(self.work, *flagged, "-o", "FlaggedByte.olean", env=env)
        self.assertIn(b"'Kern.FlaggedByte.images' depends on axioms: [propext]", check.stdout)
        self.assertIn(b"'Kern.FlaggedByte.exact_result' depends on axioms: "
                      b"[propext, Classical.choice, Quot.sound]", check.stdout)
        replay = invoke(self.work, checker, "-v", "FlaggedByte", env=env)
        self.assertIn(b"replaying FlaggedByte", replay.stdout + replay.stderr)
        # Shift the edge to the second arm by one byte or one instruction.
        # The altered binaries are proof inputs only. Never execute them.
        for arch, branch, wrong in (("x86_64", "0f841b000000", "0f841c000000"),
                                    ("aarch64", "0a000014", "0b000014")):
            path = self.work / f"flagged-byte-{arch}"
            original = path.read_bytes()
            code = original[176:int.from_bytes(original[24:32], "little")]
            self.assertEqual(code.count(bytes.fromhex(branch)), 1)
            changed = code.replace(bytes.fromhex(branch), bytes.fromhex(wrong))
            try:
                path.write_bytes(original[:176] + changed + original[176+len(code):])
                self.assertIn(b"false", invoke(self.work, *flagged, status=1, env=env).stdout)
            finally:
                path.write_bytes(original)

        for arch in PORTS:
            flags = ("--target", arch, *LOCAL, "--spec", EX / "specs/exclusive.kn")
            self.build(EX / "exclusive.kn", flags, self.work / f"exclusive-{arch}")
        shutil.copyfile(ROOT / "proofs/Exclusive.lean", self.work / "Exclusive.lean")
        exclusive = (*lean, "Exclusive.lean")
        check = invoke(self.work, *exclusive, "-o", "Exclusive.olean", env=env)
        self.assertIn(b"'Kern.Exclusive.images' depends on axioms: [propext]", check.stdout)
        self.assertIn(b"'Kern.Exclusive.exact_result' depends on axioms: "
                      b"[propext, Quot.sound]", check.stdout)
        replay = invoke(self.work, checker, "-v", "Exclusive", env=env)
        self.assertIn(b"replaying Exclusive", replay.stdout + replay.stderr)
        # Flip only the final comparison, then separately move the branch.
        for arch, mutations in (
            ("x86_64", (("0f95c0", "0f94c0", 3), ("0f840c000000", "0f840d000000", 1))),
            ("aarch64", (("e0079f9a", "e0179f9a", 3), ("03000014", "04000014", 1))),
        ):
            path = self.work / f"exclusive-{arch}"
            original = path.read_bytes()
            end = int.from_bytes(original[24:32], "little")
            code = original[176:end]
            for pattern, wrong, count in mutations:
                self.assertEqual(code.count(bytes.fromhex(pattern)), count)
                before, _, after = code.rpartition(bytes.fromhex(pattern))
                changed = before + bytes.fromhex(wrong) + after
                try:
                    path.write_bytes(original[:176] + changed + original[end:])
                    result = invoke(self.work, *exclusive, status=1, env=env)
                    self.assertIn(b"false", result.stdout)
                finally:
                    path.write_bytes(original)

    def test_native_answers(self):
        for arch, prefix in PORTS.items():
            self.build(EX / "replace-bits.kn", ("--target", arch, *LOCAL),
                       self.work / f"replace-bits-{arch}")
            self.build(EX / "guarded-fields.kn", ("--target", arch, *LOCAL),
                       self.work / f"guarded-fields-{arch}")
            for a, b, c in answers():
                for name, expected in (("replace-bits", (a & ~c) | (b & c)),
                                       ("guarded-fields", (a & ~c) | (b & c)),
                                       ("mask", (a & c) | (b & ~c)),
                                       ("vote-bits", (a & b) | (a & c) | (b & c))):
                    program = self.work / f"{name}-{arch}"
                    result = invoke(self.work, *prefix, program, str(a), str(b), str(c))
                    self.assertEqual(result.stdout, f"{expected}\n".encode(), (arch, name, a, b, c))

    def test_forms_and_input_order(self):
        for arch, operations in OPS.items():
            for name, (mnemonic, encoded) in zip(NAMES, operations, strict=True):
                args = "x" if name == "bnot" else "x,y"
                reference = f"{name}({args})"
                images = []
                for body in (reference, f'asm.checked({args}) "{mnemonic}"',
                             f'bytes.checked({args}) "{encoded}"'):
                    self.src.write_text(f"fn main({args})={body}\nlaw same({args})=main({args})=={reference}")
                    for flags in (LOCAL, ()):
                        invoke(self.work, ROOT / "kern-cross", "build", self.src, "--target", arch,
                               *flags, "-o", self.output)
                        images.append(self.output.read_bytes())
                self.assertTrue(all(data == images[0] for data in images))
            self.src.write_text("fn first(x)=bnot(x)\nfn main(a,b)=bxor(first(a),first(b))")
            invoke(self.work, ROOT / "kern-cross", "build", self.src, "--target", arch,
                   "--no-solver", "-o", self.output)
            result = invoke(self.work, *PORTS[arch], self.output, "5", "8")
            self.assertEqual(result.stdout, b"13\n")

    def test_field_instructions(self):
        src = EX / "replace-bits.kn"
        _, laws = src.read_text().split("\n", 1)
        for arch, (add, sub, _) in PAIRS.items():
            flags = ("--target", arch, *LOCAL)
            reference = self.work / f"fields-{arch}"
            self.build(src, flags, reference)
            for i, form in enumerate(("asm", "bytes")):
                clear = f'{form}.checked(x,bit(x,m)) "{sub[i]}"'
                insert = f'{form}.checked({clear},bit(y,m)) "{add[i]}"'
                program = f"fn main(x,y,m)={insert}\n{laws}"
                self.src.write_text(program)
                self.compare(self.src, flags, reference)
                # Changing the mask can introduce a carry in the checked
                # instruction. A failed build must preserve its destination.
                self.src.write_text(program.replace("bit(y,m)", "bit(y,bnot(m))", 1))
                failure = invoke(self.work, ROOT / "kern-cross", "--json", "build", self.src,
                                 *flags, "-o", self.output, status=1)
                self.assertEqual(json.loads(failure.stderr)["code"], "E47")
                self.assertEqual(self.output.read_bytes(), reference.read_bytes())

    def test_selected_instructions(self):
        src = EX / "reserve-bits.kn"
        for arch, (add, sub, _) in PAIRS.items():
            flags = ("--target", arch, *LOCAL)
            reference = self.work / f"reserve-{arch}"
            self.build(src, flags, reference)
            for i, form in enumerate(("asm", "bytes")):
                program = src.read_text().replace("x+m", f'{form}.checked(x,m) "{add[i]}"')
                program = program.replace("x-m", f'{form}.checked(x,m) "{sub[i]}"')
                self.src.write_text(program)
                self.compare(self.src, flags, reference)
                for guard in ("bit(x,m)==0", "bit(x,m)==m"):
                    self.src.write_text(program.replace(guard, "bit(x,m)==x", 1))
                    failure = invoke(self.work, ROOT / "kern-cross", "--json", "build", self.src,
                                     *flags, "-o", self.output, status=1)
                    self.assertEqual(json.loads(failure.stderr)["code"], "E47")
                    self.assertEqual(self.output.read_bytes(), reference.read_bytes())
            # Cover both branches, including cases where eagerly
            # evaluating the busy arm's unused sum would overflow.
            for x, y, mask in answers():
                for request in (mask, y & ~x):
                    result = invoke(self.work, *PORTS[arch], reference, str(x), str(request))
                    expected = x if x & request else x | request
                    self.assertEqual(result.stdout, f"{expected}\n".encode(), (arch, x, request))

    def test_guarded_instructions(self):
        src = EX / "guarded-fields.kn"
        for arch, (add, sub, _) in PAIRS.items():
            flags = ("--target", arch, *LOCAL)
            reference = self.work / f"guarded-{arch}"
            self.build(src, flags, reference)
            for i, form in enumerate(("asm", "bytes")):
                program = src.read_text().replace("x+y", f'{form}.checked(x,y) "{add[i]}"')
                program = program.replace("x-y", f'{form}.checked(x,y) "{sub[i]}"')
                self.src.write_text(program)
                self.compare(self.src, flags, reference)
                for required in ("bit(x,y)==0", "bit(x,y)==y"):
                    self.src.write_text(program.replace(required, "bit(x,y)==x"))
                    failure = invoke(self.work, ROOT / "kern-cross", "--json", "build", self.src,
                                     *flags, "-o", self.output, status=1)
                    self.assertEqual(json.loads(failure.stderr)["code"], "E47")
                    self.assertEqual(self.output.read_bytes(), reference.read_bytes())

    def test_signed_pairs(self):
        for arch, operations in PAIRS.items():
            flags = ("--target", arch)
            for op, (mnemonic, encoded) in zip("+-*", operations, strict=True):
                reference = self.work / "ordinary"
                self.src.write_text(f"fn main()=7{op}(-13)")
                self.build(self.src, flags, reference)
                for form, text in (("asm", mnemonic), ("bytes", encoded)):
                    checked = f'{form}.checked(x,y) "{text}"'
                    self.assertEqual(self.error("fn main(x,y)=" + checked, *flags), "E30")
                    self.assertEqual(self.error(f'fn main()={form}.checked(0) "{text}"', *flags), "E23")
                    self.assertEqual(self.error(f'fn main()={form}.checked(1,true) "{text}"', *flags), "E10")
                    self.src.write_text(f'fn main()={form}.checked(7,-13) "{text}"')
                    self.compare(self.src, flags, reference)
                self.assertEqual(self.error(f'raw fn main(x)=asm(x) "{mnemonic}"', *flags, "--raw"), "E60")
                for bad in (encoded[:-2], "00"+encoded, encoded+"00", encoded*2):
                    self.assertIn(self.error(f'fn main()=bytes.checked(1,2) "{bad}"', *flags),
                                  ("E59", "E64"))
            port = EX / f"ports/predict-{arch}.kn"
            overflow = port.read_text().replace("1844674407370955161", "1844674407370955162")
            self.assertEqual(self.error(overflow, *flags), "E30")
            wrong = port.read_text().replace(operations[1][0], operations[0][0])
            self.assertEqual(self.error(wrong, *flags, "--strict", "--spec",
                                        EX / "specs/predict.kn"), "E34")

    def test_instruction_boundary(self):
        for arch, operations in OPS.items():
            flags = ("--target", arch, "--no-solver")
            allowed = {bytes.fromhex(s) for _, s in operations[:3] + PAIRS[arch]}
            for original in allowed:
                for bit in range(8 * len(original)):
                    changed = bytearray(original)
                    changed[bit // 8] ^= 1 << (bit % 8)
                    self.src.write_text(f'fn main()=bytes.checked(1,2) "{changed.hex()}"')
                    invoke(self.work, ROOT / "kern-cross", "check", self.src, *flags,
                           status=int(bytes(changed) not in allowed))
            binary, unary = operations[0][1], operations[3][1]
            for args, word in (("1", binary), ("1,2", unary), ("1,2", binary*2),
                               ("1,2", "4801c0" if arch == "x86_64" else "0000008b"),
                               ("1,2", "00" + binary), ("1,2", binary + "00")):
                code = self.error(f'fn main()=bytes.checked({args}) "{word}"', *flags)
                self.assertIn(code, ("E23", "E59", "E64"))
            self.assertEqual(self.error(f'fn main()=bytes.checked(1,true) "{binary}"', *flags), "E10")
            self.assertEqual(self.error(f'law bad()=bytes.checked(1,2) "{binary}"==0', *flags), "E62")

    def test_no_silent_narrowing(self):
        for arg in ("x:int", "x:nat"):
            self.assertEqual(self.error(f"law bad({arg})=bxor(x,0)==x", "--order"), "E39")
        self.assertEqual(self.error("law bad()=bit(9223372036854775807+1,0)==0"), "E39")
        self.assertEqual(self.error("fn main(x)=bit(x+1,0)"), "E30")
        self.assertEqual(self.error("fn main(x)=bit(x,false)"), "E10")
        self.assertEqual(self.error("fn main(x)=bxor(x)"), "E23")
        # A previously declared function keeps its meaning, even in a bitwise program.
        self.src.write_text("fn bit(x:i32,y:i32)=x+y\nfn main()=bxor(0,bit(2,3))\nlaw kept()=main()==5")
        invoke(self.work, ROOT / "kern", "check", self.src)

    def test_fail_closed(self):
        # Disequality as an assumption, Boolean equality and non-pointwise
        # connectives must never be treated as independent bit constraints.
        cases = (
            "law high(x)=bxor(x,-9223372036854775808)==x",
            "law weak(x) req bxor(x,0)!=0 = x==-1",
            "law logic(x)=bxor(x,0)==0 || x==-1",
            "law equality(x)=(bxor(x,0)==0)==(x==-1)",
            "law mask(x) req bit(x,1)==1 = x==1",
            "law mixed(x)=min(bxor(x,0),0)==0",
            "law none(x) req bit(x,0)==1 = bxor(x,x)==0",
            "never wrong(x)=bit(x,-1)!=0",
            "law overlap(x,p)=bor(bxor(x,p),bxor(x,p))==x",
        )
        for source in cases:
            with self.subTest(source=source):
                self.assertEqual(self.error(source, *LOCAL), "E47")
        self.assertEqual(self.error("law high(x)=bxor(x,x)==1", "--order"), "E34")
        self.assertEqual(self.error("never bad(x)=bxor(x,x)==0", "--order"), "E35")
        # Shared bad bits break the three-copy guarantee.
        wrong = (EX / "vote-bits.kn").read_text() + "law bad(x,p)=main(x,bxor(x,p),bxor(x,p))==x"
        self.assertEqual(self.error(wrong, *LOCAL), "E47")

    def test_generated_equations(self):
        rng = random.Random(5386)
        for i in range(48):
            # Every position of each literal retains its own truth table.
            const = rng.randrange(-LIMIT, LIMIT)
            mask = str(const)
            change = 0 if i % 2 else 1 << (i % 63)
            expected = const ^ change
            src = (f"fn main(x,y)=bxor(bxor(x,{mask}),y)\n"
                   f"law test(x,y)=main(x,y)==bxor({expected},bxor(y,x))")
            self.src.write_text(src)
            invoke(self.work, ROOT / "kern", "check", self.src, *LOCAL, status=int(change != 0))


if __name__ == "__main__":
    unittest.main()
