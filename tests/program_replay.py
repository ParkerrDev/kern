"""Counterexamples, release controls and the two native Lights programs."""
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from evaluation.builds.runner import crc32c
from native.desktop.build import build
from rune.hello.build import SPEC, compose
from tools import lights_replay as lights, program_replay as proof
from tools.module_replay import ARM, X86
from tools.program_decode import decode

ROOT = Path(__file__).resolve().parents[1]


def seal(data):
    return data[:-4] + crc32c(data[:-4]).to_bytes(4, "little")


def alter(data, old, new):
    before, after = bytes.fromhex(old), bytes.fromhex(new)
    if data.count(before) != 1 or len(before) != len(after):
        raise AssertionError(old)
    return seal(data.replace(before, after))


def literal(value, cpu):
    if cpu == "x86_64":
        return bytes.fromhex("48b8") + value.to_bytes(8, "little", signed=True)
    val = value % (1 << 64)
    return b"".join((op + (((val >> (i * 16)) & 65535) << 5)).to_bytes(4, "little")
                    for i, op in enumerate([0xd2800000, 0xf2a00000, 0xf2c00000, 0xf2e00000]))


def binary(cpu, x, y, operation):
    layout = X86 if cpu == "x86_64" else ARM
    machine = 62 if cpu == "x86_64" else 183
    body = (layout.enter + literal(x, cpu) + layout.save + literal(y, cpu) + layout.swap +
            bytes.fromhex(operation) + layout.leave)
    header = struct.pack("<4sIIIQQ", b"KPM1", machine, 0, 32, 40 + len(body), 344)
    return seal(header + body + b"KRN1" + bytes(4))


class Programs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        cls.src = compose(cls.work)
        cls.rule = SPEC.read_bytes()
        cls.images, cls.direct = [], []
        for cpu in lights.CPUS:
            for flags, suffix, images in ((["--module"], ".kpm", cls.images), ([], "", cls.direct)):
                path = cls.work / (cpu + suffix)
                subprocess.run([ROOT / "kern-cross", "build", cls.src, "--spec", SPEC,
                                "--target", cpu, *flags, "-o", path], check=True, timeout=20)
                images.append(path.read_bytes())

    def test_published(self):
        out = self.work / "queries"
        report = proof.verify(self.rule, self.images, output=out, linux_images=self.direct)
        lights.check_motion(self.images, report, out)
        # The published Linux image predates the offset-based CRC loop.
        # Bind the live verifier bytes and recover the original file hash
        # from that one substitution and the resulting seal.
        expected = json.loads((ROOT / "docs/proofs/Lights.json").read_bytes())
        self.assertEqual(expected["modules"][0]["cpu"], "x86_64")
        previous = alter(self.direct[0],
                         "b8ffffffff0fbae11473334819feeb10f2480f38f14437f1f2480f38f14437f9"
                         "4883c61073ea4883ee0f740bf20f38f0043748ffc675f54889fef7d0eb23",
                         "0fbae1147333b8ffffffff4889f94829f148c1e903740ff2480f38f1064883c6"
                         "0848ffc975f14839fe730af20f38f00648ffc6ebf1f7d0eb28b8ffffffff")
        self.assertEqual(proof.digest(previous), expected["modules"][0]["linux_sha256"])
        expected["modules"][0]["linux_sha256"] = "b1fb9076e3232a2c1197a32fb8410e4e7dc4e4fb4fe61139b564c907420a9af6"
        self.assertEqual(report, expected)
        for row in report["modules"]:
            self.assertEqual((row["reachable"], row["functions"]), (9, 13))
            for name, digest in row["queries"].items():
                file = out / name
                self.assertEqual(proof.digest(file.read_bytes()), digest)
                self.assertEqual(subprocess.check_output([proof.solver_path(), file], timeout=25), b"unsat\n")

    def test_kits_and_settling_proof(self):
        report = lights.check()
        self.assertEqual([m["sha256"] for m in report["modules"]], list(map(proof.digest, self.images)))

    def test_resealed_wrong_answers(self):
        changes = (("48c7c0204e0000", "48c7c0214e0000"), ("00c489d2", "20c489d2"))
        for module, (old, new) in zip(self.images, changes, strict=True):
            changed = alter(module, old, new)
            with self.assertRaisesRegex(proof.Counterexample, "result") as exc:
                proof.verify(self.rule, [changed])
            witness = exc.exception.model
            self.assertEqual(witness["arg4"], 5)
            self.assertEqual(witness["answer"], witness["arg1"] + 20001)

    def test_index_check(self):
        changes = (("483d090000007202", "483d080000007202"), ("1f2400f143000054", "1f2000f143000054"))
        for module, (old, new) in zip(self.images, changes, strict=True):
            with self.assertRaisesRegex(proof.Counterexample, "safety") as exc:
                proof.verify(self.rule, [alter(module, old, new)])
            self.assertEqual(exc.exception.model["arg4"], 8)

    def test_call_and_branch_destinations(self):
        for module in self.images:
            program = decode(module, 7)
            items = [item for fn in program.functions.values() for item in fn.code.items()]
            for kind, error in (("call", "earlier function"), ("zero", "instruction boundary")):
                pc = next(i for i, op in items if op[0] == kind)
                changed = bytearray(module)
                if program.cpu == "x86_64":
                    offset = pc + (1 if kind == "call" else 5)
                    changed[offset:offset+4] = (1).to_bytes(4, "little")
                else:
                    offset = pc + (0 if kind == "call" else 8)
                    changed[offset:offset+4] = (0x94000000 if kind == "call" else 0x14000000).to_bytes(4, "little")
                with self.assertRaisesRegex(ValueError, error):
                    decode(seal(bytes(changed)), 7)

    def test_tail_and_frame(self):
        changes = (("8f8518000000", "8f8520000000"), ("808740f8a00f00f9", "808740f8a01300f9"))
        for module, (old, new) in zip(self.images, changes, strict=True):
            with self.assertRaisesRegex(ValueError, "tail slot"):
                decode(alter(module, old, new), 7)
            with self.assertRaisesRegex(ValueError, "stack budget"):
                decode(seal(module[:24] + (336).to_bytes(8, "little") + module[32:]), 7)

    def test_direct_entry(self):
        for i, (module, direct) in enumerate(zip(self.images, self.direct, strict=True)):
            program = decode(module, 7)
            for offset in (198, int.from_bytes(direct[24:32], "little") + (248 if i == 0 else -4)):
                changed = bytearray(direct)
                changed[offset] ^= 1
                with self.assertRaisesRegex(ValueError, "code differs|main call|entry metadata"):
                    proof.linux(seal(bytes(changed)), module, program)

    def test_division_and_overflow(self):
        for cpu, div, add in (("x86_64", "489948f7f9", "4801c8"), ("aarch64", "000cc19a", "0000018b")):
            for x, y, answer in ((7, -3, -2), (-7, 3, -2), (-7, -3, 2), (0, 13, 0)):
                result = proof.verify(f"spec()=out=={answer}".encode(), [binary(cpu, x, y, div)])
                self.assertTrue(result["verified"])
            for x, y, opcode in ((0, 0, div), (-(1 << 63), -1, div), ((1 << 63)-1, 1, add)):
                with self.assertRaisesRegex(proof.Counterexample, "safety"):
                    proof.verify(b"spec()=out==0", [binary(cpu, x, y, opcode)])

    def test_ambiguous_rule_and_parser(self):
        module = binary("x86_64", 8, -4, "4801c8")
        with self.assertRaisesRegex(proof.Counterexample, "unique") as exc:
            proof.verify(b"spec()=3<=out<=5", [module])
        self.assertNotEqual(exc.exception.model["other"], 4)
        good = b"spec()=out==if 2<3<=3 && !false { 4 } else { 4/0 }"
        self.assertTrue(proof.verify(good, [module])["verified"])
        for bad in (good + b")", b"spec()=out==4/0", b"spec()=out==clamp(4,7,3)",
                    b"spec()=out==4 && 1", b"spec()={let out=4;out==4}"):
            with self.assertRaises(ValueError):
                proof.verify(bad, [module])

    def test_solver_failure(self):
        with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "unknown", "")):
            with self.assertRaisesRegex(ValueError, "inconclusive"):
                proof.verify(self.rule, self.images)

    def test_release_failure_is_atomic(self):
        output = self.work / "release"
        for target in ("x86_64-linux", "aarch64-windows"):
            output.write_bytes(b"previous")
            with patch.object(proof, "solver_path", return_value="/bin/false"):
                with self.assertRaisesRegex(ValueError, "solver rejected"):
                    build(self.src, SPEC, output, target, program_proof=True)
            self.assertEqual(output.read_bytes(), b"previous")
            with self.assertRaisesRegex(ValueError, "unsupported program operation"):
                build(ROOT / "examples/sensors.kn", ROOT / "examples/specs/median.kn",
                      output, target, program_proof=True)
            self.assertEqual(output.read_bytes(), b"previous")

    def test_motion_rejects_idle_click(self):
        # Change the event == 1 comparison to event == 0 so an idle
        # update with the pointer over the switch can flip its value.
        changes = (("488985e8ffffff488b85280000005048c7c001000000", "488985e8ffffff488b85280000005048c7c000000000"),
                   ("400000f9a20080d2a20f028b400040f9808f1ff8200080d2",
                    "400000f9a20080d2a20f028b400040f9808f1ff8000080d2"))
        for image, (old, new) in zip(self.images, changes, strict=True):
            query, names = lights.motion(alter(image, old, new))
            with self.assertRaisesRegex(proof.Counterexample, "motion") as exc:
                proof.solve(proof.solver_path(), query, "motion", names)
            self.assertEqual(exc.exception.model["arg3"], 0)

    def test_release_and_motion(self):
        for cpu in lights.CPUS:
            dest = self.work / ("release-" + cpu)
            build(self.src, SPEC, dest, cpu + "-linux", program_proof=True)
            self.assertEqual(dest.read_bytes(), self.direct[lights.CPUS.index(cpu)])
            emulator = shutil.which("qemu-aarch64-static")
            if cpu == "aarch64" and emulator is None:
                continue
            command = [dest] if cpu == "x86_64" else [emulator, dest]
            for on in (0, 1):
                x, v = (1-on)*160000, 0
                for step in range(1, 39):
                    x, v = (int(subprocess.check_output(
                        [*command, str(on), str(x), str(v), "0", field, "0", "0"],
                        timeout=5)) for field in ("1", "2"))
                    if step == 36:
                        self.assertEqual((x, v), (on*160000, 2*on-1))
                    if step >= 37:
                        self.assertEqual((x, v), (on*160000, 0))

    def test_command(self):
        args = [sys.executable, "-B", "-m", "tools.program_replay", "--spec", SPEC,
                "--linux-image", self.work / "x86_64", self.work / "x86_64.kpm"]
        result = subprocess.run(args, capture_output=True, timeout=60, check=True)
        self.assertTrue(json.loads(result.stdout)["verified"])
        result = subprocess.run([*args, "--target", "aarch64"], capture_output=True, timeout=15)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(json.loads(result.stderr)["verified"])


if __name__ == "__main__":
    unittest.main()
