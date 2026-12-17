"""Check the word replay command, including the boundary between Python and Lean."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from evaluation.builds.runner import crc32c
from tools import arithmetic_replay as arithmetic, lean_replay, word_replay as proof

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples"
TARGETS = ("x86_64", "aarch64")
COMMAND = [sys.executable, "-B", "-m", "tools.word_replay"]


def seal(data):
    return data[:-4] + crc32c(data[:-4]).to_bytes(4, "little")


def compile_pair(work, source, spec, name, flags=("--order", "--no-solver")):
    result = []
    for cpu in TARGETS:
        path = work / f"{name}-{cpu}.kpm"
        subprocess.run([ROOT / "kern-cross", "build", str(source).format(cpu=cpu),
                        "--spec", spec, "--module", "--target", cpu, *flags,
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

    def test_stack_rejects_changed_encoder(self):
        # Rebuild the encoder in isolation. Its own byte comparison would
        # accept modules made with these changes. The decoder must disagree.
        work = self.work / "changed"
        work.mkdir()
        lean_replay.prepare(work, ("WordProof",))
        source = (lean_replay.PROOFS / "WordReplay.lean").read_text()
        changes = (
            ("8*(n+1-i.val)", "8*(n+2-i.val)"),           # one slot higher
            ("(n+1-i.val)*32", "(n-i.val)*32"),           # one slot lower
            (".x86, .save => [0x50]", ".x86, .save => []"),
            ("0xf8408780", "0xf8410780"),                 # pop 16 bytes
            ("0x24,8,0xc3", "0x24,16,0xc3"),              # short identity
            ("0xa8c17b9d", "0xa8c17b9c"),                 # restore into X28
        )
        for old, new in changes:
            self.assertEqual(source.count(old), 1, old)
            source = source.replace(old, new)
        (work / "WordReplay.lean").write_text(source)
        lean_replay.check(work, "WordReplay", compile_module=True)
        lean_replay.prepare(work, ("WordStack",))
        lean_replay.verify(work, """import WordStack
open Kern.WordReplay Slop.WordStack
example : matchesOp (n := 3) .x86 (.load 1) = false := by decide +kernel
example : matchesOp (n := 3) .arm (.load 1) = false := by decide +kernel
example : matchesOp (n := 2) .x86 .save = false := by decide +kernel
example : matchesOp (n := 2) .arm .swap = false := by decide +kernel
example : frame (n := 1) .x86 [.load 0] ≠ layout (n := 1) .x86 [.load 0] := by decide +kernel
example : accepts (n := 0) .arm [.literal 1] = false := by decide +kernel
example : accepts (n := 0) .x86 [.literal 1] = true := by decide +kernel
""", [])

    def test_stack_access_boundaries(self):
        lean_replay.replay("""import WordStack
open Slop.WordStack
def f : Frame 2 := ⟨1, 1, by decide, by decide⟩
def r : Registers := ⟨7, 13, 1, fun j => BitVec.ofNat 64 j⟩
example : (step f r (.read 1)).isNone := by decide +kernel
example : (step f r (.read 4)).isNone := by decide +kernel
example : (step f r .swap).isNone := by decide +kernel
example : (step f {r with sp := 0} .push).isNone := by decide +kernel
example : (run f .x86 r [[0x50], [0x50]]).isNone := by decide +kernel
example : (decode .x86 [0x48,0x8b,0x85,17,0,0,0]).isNone := by decide +kernel
example : (decode .arm [0,0,0x80,0xd2,0,0,0xc0,0xf2]).isNone := by decide +kernel
example : (decode .x86 [0x48,0xc7,0xc0,256,0,0,0]).isNone := by decide +kernel
""", proof.BITWISE_MODULES, [])

    def test_linux_caller_bits(self):
        # Reseal every mutation. The wrapper check must reject it without
        # relying on a stale checksum. No changed image is ever executed.
        total = 0
        for cpu, path in zip(TARGETS, self.paths, strict=True):
            exe = self.work / cpu
            subprocess.run([ROOT / "kern-cross", "build", EX / f"ports/mask-{cpu}.kn",
                            "--spec", self.spec, "--target", cpu, "--order", "--no-solver",
                            "-o", exe], check=True, timeout=20)
            image, module = exe.read_bytes(), path.read_bytes()
            body = proof.linux_frame(image, module, cpu)
            self.assertEqual(body, module[32:-8])
            for pos in (*range(176), *range(176 + len(body), len(image)-4)):
                for bit in range(8):
                    changed = bytearray(image)
                    changed[pos] ^= 1 << bit
                    with self.subTest(cpu=cpu, pos=pos, bit=bit), self.assertRaises(ValueError) as exc:
                        proof.linux_frame(seal(bytes(changed)), module, cpu)
                    self.assertNotIn("checksum mismatch", str(exc.exception))
                    total += 1
            for pos in range(len(image)-4, len(image)):
                changed = bytearray(image)
                changed[pos] ^= 1
                with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                    proof.linux_frame(bytes(changed), module, cpu)
            # Exercise the command boundary with a shortened entry stub.
            short = bytearray(image[:-5] + image[-4:])
            short[96:112] = len(short).to_bytes(8, "little") * 2
            with self.assertRaisesRegex(ValueError, "caller size"):
                proof.verify(self.source, [module], linux_images=[seal(bytes(short))])
        self.assertEqual(total, 8 * (176 + 342 + 176 + 8 + 360))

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


class FieldReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        cls.src = EX / "replace-bits.kn"
        cls.spec = EX / "specs/replace-bits.kn"
        cls.source = cls.spec.read_bytes()
        cls.rule = proof.Specification(cls.source)
        cls.paths = compile_pair(cls.work, cls.src, cls.spec, "fields")
        lean_replay.prepare(cls.work, proof.FIELD_MODULES)

    def test_published_fields(self):
        linux = []
        for cpu in TARGETS:
            path = self.work / f"fields-{cpu}"
            subprocess.run([ROOT / "kern-cross", "build", self.src, "--spec", self.spec,
                            "--target", cpu, "--order", "--no-solver", "-o", path],
                           check=True, timeout=20)
            linux.append(path.read_bytes())
        images = [p.read_bytes() for p in self.paths]
        output = self.work / "ReplaceBits.lean"
        report = proof.verify(self.source, images, output=output, linux_images=linux)
        self.assertTrue(report["verified"])
        self.assertEqual([row["linux_sha256"] for row in report["modules"]],
                         [proof.digest(data) for data in linux])
        self.assertEqual(output.read_bytes(), (ROOT / "docs/proofs/ReplaceBits.lean").read_bytes())
        for i, original in enumerate(linux):
            frame = images[i][32:-8]
            changed = seal(original.replace(frame, frame[:-1] + b"\0", 1))
            self.assertNotEqual(changed, original)
            with self.assertRaises(ValueError):
                proof.verify(self.source, [images[i]], linux_images=[changed])

    def reject(self, original, before, after, reason):
        damaged = seal(original.replace(bytes.fromhex(before), bytes.fromhex(after), 1))
        self.assertNotEqual(original, damaged)
        path = self.work / "changed.kpm"
        path.write_bytes(damaged)
        subprocess.run([ROOT / "kern", "audit", path], check=True, capture_output=True, timeout=10)
        output = self.work / "refused.lean"
        with self.assertRaisesRegex(ValueError, reason):
            proof.verify(self.source, [damaged], output=output)
        self.assertFalse(output.exists())
        return damaged

    def test_arithmetic_mutations(self):
        # Both substitutions leave the projected XOR table unchanged.
        # The certificate must fail even if the Python precheck is bypassed.
        for path, add, sub in zip(self.paths, ("4801c8", "0000018b"),
                                  ("4829c8", "000001cb"), strict=True):
            data = path.read_bytes()
            for before, after, reason in ((add, sub, "borrow"), (sub, add, "carry")):
                bad = self.reject(data, before, after, reason)
                cpu, term = proof.decode(bad, self.rule.names)
                text = proof.certificate(self.source, self.rule, [(bad, cpu, term)])
                with self.assertRaisesRegex(ValueError, "(?s)Lean rejected Certificate.*safe.*is false"):
                    lean_replay.verify(self.work, text, ["checked0", "stack0"])

    def test_wrong_operand(self):
        # Load x instead of y for insertion. Arithmetic stays safe, but
        # replacing the selected bits with themselves violates the rule.
        for path, y, x in zip(self.paths, ("488b8518000000", "620080d2"),
                              ("488b8520000000", "820080d2"), strict=True):
            bad = self.reject(path.read_bytes(), y, x, "contradicts")
            cpu, term = proof.decode(bad, self.rule.names)
            model = proof.witness(self.rule, term)
            a, b, m = (model["inputs"][key] for key in "xym")
            self.assertEqual(model["decoded"], a)
            self.assertEqual(model["expected"], (a & ~m) | (b & m))
            self.assertNotEqual(model["expected"], a)
            text = proof.certificate(self.source, self.rule, [(bad, cpu, term)])
            with self.assertRaisesRegex(ValueError, "(?s)Lean rejected Certificate.*agrees.*is false"):
                lean_replay.verify(self.work, text, ["checked0", "stack0"])

    def test_mixed_implementations(self):
        # Both implementations use the same specification. Only the
        # first needs the arithmetic proof, including a signed literal.
        images = []
        src = self.work / "other.kn"
        for i, body in enumerate(("bit(x,bnot(m))+bit(y,bit(m,-1))",
                                  "bor(bit(x,bnot(m)),bit(y,m))")):
            src.write_text(f"fn main(x,y,m)={body}")
            paths = compile_pair(self.work, src, self.spec, f"other{i}")
            images.extend(p.read_bytes() for p in paths)
        self.assertEqual(len(set(images)), 4)
        self.assertTrue(proof.verify(self.source, images)["verified"])

    def test_plain_arithmetic_keeps_integer_proof(self):
        # The intermediate 1+1 needs a carry but fits a signed word.
        # Without bitwise operations the ordinary signed proof applies.
        src = self.work / "plain.kn"
        src.write_text("fn main(x)=(1+1-2)+x")
        spec = self.work / "plain-spec.kn"
        spec.write_text("spec(x)=out==x")
        paths = compile_pair(self.work, src, spec, "plain", ())
        for p in paths:
            _, term = proof.decode(p.read_bytes(), [b"x"])
            self.assertTrue(term.contains(("add",)))
        output = self.work / "Plain.lean"
        self.assertTrue(proof.verify(spec.read_bytes(), [p.read_bytes() for p in paths],
                                     output=output)["verified"])
        self.assertIn("import ArithmeticStack", output.read_text())

    def test_signed_intermediates(self):
        lean_replay.verify(self.work, """import FieldReplay
open Kern.WordReplay Kern.WordProof Kern.FieldReplay
def args : Env 0 := fun i => i.elim0
example : (step args 0 ⟨0x7fffffffffffffff,1,[]⟩ .add).isNone := by decide +kernel
example : (step args 0 ⟨0x8000000000000000,1,[]⟩ .sub).isNone := by decide +kernel
example : (step args 0 ⟨0x8000000000000000,0x8000000000000000,[]⟩ .sub).isSome := by decide +kernel
example : safe (n := 0) (.bin .band (.bin .add (.lit 1) (.lit 1)) (.lit 0)) = false :=
  by decide +kernel
example : safe (n := 0) (.bin .band (.bin .sub (.lit 0) (.lit 1)) (.lit 0)) = false :=
  by decide +kernel
""", [])


class Arithmetic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        cls.spec = EX / "specs/odd.kn"
        cls.source = cls.spec.read_bytes()
        cls.rule = arithmetic.Specification(cls.source)
        cls.paths = compile_pair(cls.work, EX / "ports/odd-{cpu}.kn", cls.spec, "odd", ())
        lean_replay.prepare(cls.work, proof.ARITHMETIC_MODULES)
        cls.kept = {}
        for name, filename in (("median", "sensors"), ("protected", "protected")):
            rule, source = EX / f"specs/{name}.kn", EX / f"{filename}.kn"
            modules = compile_pair(cls.work, source, rule, name, ())
            direct = []
            for cpu in TARGETS:
                path = cls.work / f"{name}-{cpu}"
                subprocess.run([ROOT / "kern-cross", "build", source, "--spec", rule,
                                "--target", cpu, "-o", path], check=True, timeout=15)
                direct.append(path)
            cls.kept[name] = (rule, modules, direct)

    def test_published_proofs(self):
        for name, cert in (("odd", "Odd"), ("clamp", "Clamp"), ("between", "Interval")):
            spec = EX / f"specs/{name}.kn"
            paths = self.paths if name == "odd" else compile_pair(
                self.work, ROOT / f"bench/compact/{name}.kn", spec, name, ())
            output = self.work / f"{cert}.lean"
            report = proof.verify(spec.read_bytes(), [p.read_bytes() for p in paths], output=output)
            self.assertTrue(report["verified"])
            self.assertEqual(output.read_bytes(), (ROOT / "docs/proofs" / output.name).read_bytes())

        lean_replay.check(self.work, "Odd", compile_module=True)
        law = (ROOT / "proofs/OddLaw.lean").read_text()
        lean_replay.verify(self.work, law, ["Kern.OddLaw.both"])

    def test_instruction_effects(self):
        from tests import instruction_effects
        instruction_effects.check(self.work)

    def test_checked_prediction(self):
        spec = EX / "specs/predict.kn"
        source = spec.read_bytes()
        ports = compile_pair(self.work, EX / "ports/predict-{cpu}.kn", spec, "predict", ("--strict",))
        plain = compile_pair(self.work, EX / "predict.kn", spec, "plain", ("--strict",))
        images = [p.read_bytes() for p in ports]
        self.assertEqual(images, [p.read_bytes() for p in plain])
        linux = []
        h = (2**63-1)//5
        bounds = (-2**63, -h-1, -h, -1, 0, 1, h, h+1, 2**63-1)
        for cpu in TARGETS:
            exe = self.work / f"predict-{cpu}"
            subprocess.run([ROOT / "kern-cross", "build", EX / f"ports/{exe.name}.kn",
                            "--strict", "--spec", spec, "--target", cpu, "-o", exe],
                           timeout=20, check=True)
            linux.append(exe.read_bytes())
            prefix = [] if cpu == "x86_64" else ["qemu-aarch64-static"]
            for x in bounds:
                for y in bounds:
                    result = subprocess.run([*prefix, exe, str(x), str(y)], timeout=10,
                                            capture_output=True, check=True)
                    expected = 3*min(h,max(-h,x)) - 2*min(h,max(-h,y))
                    self.assertEqual(result.stdout, f"{expected}\n".encode(), (cpu, x, y))
        output = self.work / "Predict.lean"
        report = proof.verify(source, images, linux_images=linux, output=output)
        self.assertTrue(report["verified"])
        self.assertEqual(output.read_bytes(), (ROOT / "docs/proofs/Predict.lean").read_bytes())
        # Changing subtraction to legal addition must still fail the independent rule.
        for image, change in zip(images, (("4829c8", "4801c8"), ("000001cb", "0000018b")), strict=True):
            self.reject_trace(self.refuse(image, *change), source, "omega")

    def test_monitored_certificates(self):
        for name, (spec, modules, direct) in self.kept.items():
            output = self.work / f"{name.title()}.lean"
            cli = [*COMMAND, "--spec", spec, "--certificate", output]
            for path in direct:
                cli += ["--linux-image", path]
            result = subprocess.run([*cli, *modules], capture_output=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            rows = json.loads(result.stdout)["modules"]
            for row, path in zip(rows, direct, strict=True):
                self.assertEqual(row["linux_sha256"], proof.digest(path.read_bytes()))
            self.assertEqual(output.read_bytes(), (ROOT / "docs/proofs" / output.name).read_bytes())

        lean_replay.check(self.work, "Median", compile_module=True)
        law = (ROOT / "proofs/SensorLaw.lean").read_text()
        lean_replay.verify(self.work, law, ["Kern.SensorLaw.sensor", "Kern.SensorLaw.agreement"])

    def test_monitor_mutations(self):
        spec, modules, direct = self.kept["protected"]
        source = spec.read_bytes()
        rule = arithmetic.Specification(source)
        for module, path, store, failure in zip(
                modules, direct, (("48894218", "48894210"), ("400001a9", "400000a9")),
                (("bf42000000", "bf43000000"), ("400880d2", "600880d2")), strict=True):
            original = module.read_bytes()
            # A modified voter still has a recognizable prefix and a valid CRC.
            changed = self.refuse(original, *store)
            self.reject_trace(changed, source, "matchesImage")
            # A valid KPM1 proof cannot vouch for a changed Linux failure exit.
            cpu, program = arithmetic.decode(original, rule.names)
            frame = proof.linux_frame(path.read_bytes(), original, cpu)
            self.assertNotEqual(frame, original[32:-8])
            first, second = map(bytes.fromhex, failure)
            altered = frame.replace(first, second, 1)
            self.assertNotEqual(altered, frame)
            text = arithmetic.certificate(source, rule, [(original, cpu, program)], [altered])
            with self.assertRaisesRegex(ValueError, "(?s)Lean rejected Certificate.*frame.*is false"):
                lean_replay.verify(self.work, text, ["checked0", "linux0"])
        images = [p.read_bytes() for p in modules]
        for paths in (direct[:1], direct[::-1]):
            with self.assertRaisesRegex(ValueError, "one Linux image|unexpected Linux image"):
                proof.verify(source, images, linux_images=[p.read_bytes() for p in paths])

    def test_monitor_operands(self):
        spec, modules, _ = self.kept["protected"]
        for module, move, end, slot in zip(
                modules, ("4889c8", "e00301aa"), (2, 12),
                (("488d95e0ffffff", "488d95e8ffffff"),
                 ("820080d2a20f02cb400440a9", "620080d2a20f02cb400440a9")), strict=True):
            data = module.read_bytes()
            with self.assertRaisesRegex(ValueError, "protected words outside frame"):
                arithmetic.decode(self.refuse(data, *slot), [b"x"])
            # RCX or X1 keeps the second observed word. Returning it after
            # the final repair is correct in healthy runs only.
            offset = len(data) - 8 - end
            altered = bytearray(data[:offset] + bytes.fromhex(move) + data[offset:])
            altered[16:24] = len(altered).to_bytes(8, "little")
            self.reject_trace(seal(bytes(altered)), spec.read_bytes(), "omega")

    def test_range_uniqueness(self):
        # All medians pass these two bounds, but other answers can pass too.
        _, modules, _ = self.kept["median"]
        loose = b"spec(a,b,c)=min(a,b)<=out<=max(a,b) && min(a,c)<=out<=max(a,c)"
        self.reject_trace(modules[0].read_bytes(), loose, "grind")
        with self.assertRaises(ValueError):
            arithmetic.Specification(loose + b" && ")
        with self.assertRaisesRegex(ValueError, "too many output ranges"):
            arithmetic.Specification(loose + b" && a<=out<=b"*31)

    def test_shared_rule_for_distinct_instructions(self):
        paths = compile_pair(self.work, EX / "odd.kn", self.spec, "portable", ())
        images = [p.read_bytes() for p in (*paths, *self.paths)]
        self.assertEqual(len(set(images)), 4)
        self.assertTrue(proof.verify(self.source, images)["verified"])

    def refuse(self, image, original, replacement):
        before, after = bytes.fromhex(original), bytes.fromhex(replacement)
        self.assertIn(before, image)
        changed = seal(image.replace(before, after, 1))
        self.assertNotEqual(changed, image)
        return changed

    def test_bad_boundaries(self):
        for path, branch, local in zip(self.paths, ("0f842a000000", "13000014"),
                                       ("488985f8ffffff", "220080d2a20f02cb400000f9"), strict=True):
            image = path.read_bytes()
            for encoded in (branch, local):
                changed = self.refuse(image, encoded, "ff" * (len(encoded)//2))
                with self.assertRaises(ValueError):
                    arithmetic.decode(changed, self.rule.names)
            with self.assertRaisesRegex(ValueError, "budget"):
                arithmetic.decode(seal(image[:24] + bytes(8) + image[32:]), self.rule.names)

    def test_signed_stack_layouts(self):
        # Check layout alone, including all 64 slots and both empty branch
        # positions. Full certificates also require initialized operands.
        lean_replay.verify(self.work, """import ArithmeticStack
open Kern.ArithmeticReplay Slop.ArithmeticStack
open Kern.WordReplay (CPU)
set_option maxRecDepth 16384
set_option maxHeartbeats 4000000
def memoryOps : List Op :=
  ((List.range 8).map Op.arg) ++
    ((List.range 64).flatMap fun i => [.store i, .load i]) ++
    [.vote .three 2, .vote .three 63, .vote .four 3, .vote .four 63,
     .save, .swap, .median, .watch]
def registerOps : List Op :=
  [.lit (-(2^63)), .lit (2^63-1), .middle, .neg, .twice, .inc, .dec, .add, .sub, .mul,
   .min, .max, .compare .lt, .compare .le, .compare .gt, .compare .ge, .compare .eq, .compare .ne]
def allOps (cpu : CPU) : Bool :=
  (memoryOps ++ registerOps).all fun op => opOK cpu .kpm 8 op (encode cpu .kpm 8 op)
example : allOps .x86 := by decide +kernel
example : allOps .arm := by decide +kernel
def joined : Code := .branch (.step (.load 63) .done)
  (.branch .done (.step (.load 0) .done) .done) (.step .inc .done)
def noElse : Code := .branch (.step (.arg 7) .done) .done (.step .dec .done)
def regions (cpu : CPU) : Bool := [joined, noElse].all fun p =>
  moduleOK cpu 8 64 p (packed cpu 8 64 p)
example : regions .x86 := by decide +kernel
example : regions .arm := by decide +kernel
""", [])

    def test_signed_stack_rejects_changed_encoder(self):
        # Rebuild both the frame and its checksum with the changed encoder.
        # The original byte matcher then agrees with the broken implementation.
        work = self.work / "changed-arithmetic"
        work.mkdir()
        for name in (*proof.BITWISE_MODULES, "Monitor"):
            (work / f"{name}.olean").hardlink_to(self.work / f"{name}.olean")
        source = (lean_replay.PROOFS / "ArithmeticReplay.lean").read_text()
        changes = (
            ("0x85] ++ le 4 (2^32 - 8*(i+1))", "0x85] ++ le 4 (2^32 - 8*(i+2))"),
            ("if store then 0xf9000040", "if store then 0xf9400040"),
            ("++ le 4 0xcb020fa2\n\n", "++ le 4 0x8b020fa2\n\n"),
            ("0xa8c10b81", "0xa8c08b81"),
            ("[0xe9] ++ le 4 distance", "[0xe9] ++ le 4 (distance+1)"),
            ("0x14000001 + distance/4", "0x14000000 + distance/4"),
            ("0xc0,0x0f,0x84]", "0xc0,0x0f,0x85]"),
        )
        for old, new in changes:
            self.assertEqual(source.count(old), 1, old)
            source = source.replace(old, new)
        (work / "ArithmeticReplay.lean").write_text(source)
        lean_replay.check(work, "ArithmeticReplay", compile_module=True)
        lean_replay.prepare(work, ("ArithmeticStack",))
        lean_replay.verify(work, """import ArithmeticStack
open Kern.ArithmeticReplay Slop.ArithmeticStack
open Kern.WordReplay (CPU)
set_option maxRecDepth 16384
set_option maxHeartbeats 4000000
def caught (cpu : CPU) (p : Code) : Bool :=
  let image := packed cpu 2 4 p
  matchesImage cpu image 2 4 p && !moduleOK cpu 2 4 p image
example : caught .x86 (.step (.store 0) (.step (.load 0) .done)) := by decide +kernel
example : caught .arm (.step (.store 0) .done) := by decide +kernel
example : caught .arm (.step (.vote .four 3) .done) := by decide +kernel
example : caught .arm (.step .save (.step .save (.step .median .done))) := by decide +kernel
example : jumpOK .x86 (jump .x86 8) 8 = false := by decide +kernel
example : caught .arm (.branch (.step .inc .done) (.step .dec .done) .done) := by decide +kernel
example : caught .x86 (.branch (.step .inc .done) .done .done) := by decide +kernel
example : moduleOK .arm 2 4 (.step (.load 0) .done)
    (packed .arm 2 4 (.step (.load 0) .done)) := by decide +kernel
""", [])

    def reject_trace(self, image, source, reason, *, witness=None, rule=None):
        proposed = arithmetic.Specification(rule or source)
        cpu, program = arithmetic.decode(witness or image, proposed.names)
        text = arithmetic.certificate(source, proposed, [(image, cpu, program)])
        with self.assertRaisesRegex(ValueError, "(?s)Lean rejected Certificate: .*" + reason):
            lean_replay.verify(self.work, text, ["checked0"])

    def test_false_witnesses(self):
        for path, branch, compare, read in zip(
                self.paths, (("0f842a000000", "0f8429000000"), ("13000014", "12000014")),
                (("0f9dc0", "0f9fc0"), ("e0b79f9a", "e0d79f9a")),
                (("488b85f8ffffff", "488b85f0ffffff"),
                 ("220080d2a20f02cb400040f9", "420080d2a20f02cb400040f9")), strict=True):
            image = path.read_bytes()
            # The original trace cannot justify a one-instruction change to the jump target.
            moved = self.refuse(image, *branch)
            self.reject_trace(moved, self.source, "matchesImage", witness=image)
            # Independently decode a valid but wrong comparison and an uninitialized local read.
            for change in (compare, read):
                self.reject_trace(self.refuse(image, *change), self.source, "omega")
        swapped = self.source.replace(b"n+4*h", b"n-4*h")
        self.reject_trace(image, swapped, "describes", rule=self.source)
        self.reject_trace(image, swapped, "omega")

    def test_empty_clamp_interval(self):
        # min(max(x,1),0) and clamp(x,1,0) would both compute 0 under a
        # naive expansion. Kern requires the lower bound to be at most the upper.
        path = self.work / "empty.kn"
        spec = self.work / "zero.spec"
        path.write_text("fn main(x) = min(max(x,1),0)")
        spec.write_text("spec(x) = out == x-x")
        image = compile_pair(self.work, path, spec, "empty", ())[0].read_bytes()
        self.reject_trace(image, b"spec(x)=out==clamp(x,1,0)", "omega")

    def test_cancelled_overflow(self):
        # Raising the cap to INT64_MAX keeps the mathematical identity and
        # the wrapped final answer. Its intermediate addition must still fail.
        source, spec = self.work / "cap.kn", self.work / "cap.spec"
        source.write_text("fn main(x)={let y=min(x,9223372036854775806); y+1-1}")
        spec.write_text("spec(x)=out==if x<9223372036854775807{x}else{9223372036854775806}")
        paths = compile_pair(self.work, source, spec, "cap", ())
        images = [p.read_bytes() for p in paths]
        self.assertTrue(proof.verify(spec.read_bytes(), images)["verified"])
        for image, cap in zip(images, (("48b8feff", "48b8ffff"), ("c0ff9fd2", "e0ff9fd2")), strict=True):
            self.reject_trace(self.refuse(image, *cap), b"spec(x)=out==x", "omega")

    def test_bad_specifications(self):
        for source in ("spec(x)={let y=y+1;out==x}", "spec(x)={let x=0;out==x}",
                       "spec(x)={let v=1;out==v+z}", "spec(x)=out==01", "spec(x)=out==ifx",
                       "spec(x)=out==2*x+1}", "spec(x)=out==x" + "+1"*60):
            with self.subTest(source=source), self.assertRaises(ValueError):
                arithmetic.Specification(source.encode())
        # Bypass parsing. The proposed right-associated expression spells
        # the same tokens as 10-3-2 and means something different.
        text = """import ArithmeticReplay
open Kern.ArithmeticReplay Kern.WordReplay
example : Kern.ArithmeticReplay.describes (ascii "spec(x)=out==10-3-2") [ascii "x"]
    (.answer (.sub (.num 10) (.sub (.num 3) (.num 2)))) = false := by decide +kernel
example : Kern.ArithmeticReplay.describes (ascii "spec(x)={lety=1;out==y}") [ascii "x"]
    (.bind (ascii "y") (.num 1) (.answer (.var 1))) = false := by decide +kernel
"""
        lean_replay.verify(self.work, text, [])


if __name__ == "__main__":
    unittest.main()
