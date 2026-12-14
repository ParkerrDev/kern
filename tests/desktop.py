"""Exercise desktop releases and both console hosts on Linux."""
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from evaluation.builds.runner import crc32c
from tools import desktop_bridge

# Keep tests/native.py out of the import path for the desktop package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "native"))
from desktop.build import HERE, ROOT, module_object, verify_image, verify_linux_frame
from desktop import build as builder

KERN = ROOT / "kern-cross"
RELEASE = (sys.executable, "-B", "-m", "native.desktop.build")
FLAGS = ("--order", "--no-solver")
CLANG = ("clang", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror")
LOW, HIGH = -(1 << 63), (1 << 63) - 1
# ELF e_machine, PE Machine and Mach-O cputype.
MACHINES = {"x86_64": (62, 0x8664, 0x01000007), "aarch64": (183, 0xaa64, 0x0100000c)}


def invoke(*args, status=0):
    result = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=30, check=False)
    if result.returncode != status:
        raise AssertionError((args, result.returncode, result.stdout[-500:], result.stderr[-500:]))
    return result


class Desktop(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.src = self.work / "identity.kn"
        self.spec = self.work / "identity.spec.kn"
        self.src.write_text("fn main(x) = { keep[4] saved = x; saved }")
        self.spec.write_text("spec(x) = out == x")
        self.out = self.work / "program"
        self.module = self.work / "module.kpm"

    def test_replayed_images(self):
        code = b"KPM1ab"
        verify_image(code, code, False)
        verify_image(b"host" + code + b"tail", code, True)
        for image, expected, linked in [
            (b"host" + code, code, False), (code + code, code, True),
            (b"hostKPM1ac", code, True), (b"", b"", False),
        ]:
            with self.subTest(image=image), self.assertRaises(ValueError):
                verify_image(image, expected, linked)

    def test_bridge_instruction_bits(self):
        self.src = ROOT / "examples/mask.kn"
        self.spec = ROOT / "examples/specs/mask.kn"
        changed = 0
        for cpu in MACHINES:
            module = self.compile_module(cpu, arity=3)
            for system in ("windows", "macos"):
                self.release(f"{cpu}-{system}", *FLAGS)
                image = self.out.read_bytes()
                region = desktop_bridge.check(image, module, cpu, system)
                self.assertEqual(region.call - region.arguments, 24)
                self.assertEqual(image[region.payload:region.payload+len(module)], module)
                for i in range(region.start, region.end):
                    for bit in range(8):
                        altered = bytearray(image)
                        altered[i] ^= 1 << bit
                        with self.assertRaises(ValueError, msg=(cpu, system, i, bit)):
                            desktop_bridge.check(altered, module, cpu, system)
                        changed += 1
                for bad in (image + module, image[:region.end] + b"x" + image[region.end:],
                            bytes(region.start) + image[region.start:]):
                    with self.assertRaises(ValueError):
                        desktop_bridge.check(bad, module, cpu, system)
        self.assertEqual(changed, 5104)

    def test_published_bridge_proofs(self):
        from tools import lean_replay, word_replay

        folder = ROOT / "docs/proofs"
        text = (folder / "Desktop.lean").read_text()
        names = ("Mask", "Voter", "Odd", "Clamp", "Interval", "Median")
        # Each of the two OS bridges must share the bytes from the existing
        # word certificate. Check this even without the original archive.
        for i, arch in enumerate((".x86", ".arm")):
            for j, name in enumerate(names):
                word = (folder / f"{name}.lean").read_text().splitlines()
                image = next(row for row in word if row.startswith(f"def image{i} :"))
                idx = i*len(names) + j
                self.assertIn(image.replace(f"image{i}", f"image{idx}"), text.splitlines())
                for k, windows in enumerate(("true", "false")):
                    link = idx*2 + k
                    self.assertIn(f"theorem linked{link} : Slop.DesktopBridge.Linked {arch} "
                                  f"{windows} bridge{link} image{idx} ", text)
        # Alter the bridge without changing the verified module. Cover an
        # input register, call offset, result store, restore and alignment.
        controls = """
open Slop.DesktopBridge
example : checks .x86 false bridge0 image0 3 144 = false := by decide +kernel
example : checks .x86 true (bridge0.set 113 60) image0 3 144 = false := by decide +kernel
example : checks .x86 true (bridge0.set 120 8) image0 3 144 = false := by decide +kernel
example : checks .arm true (bridge12.set 148 20) image6 3 192 = false := by decide +kernel
example : checks .arm true (bridge12.set 160 0) image6 3 192 = false := by decide +kernel
example : checks .arm false bridge13 image6 3 196 = false := by decide +kernel
"""
        lean_replay.replay(text + controls, (*word_replay.BITWISE_MODULES, "DesktopBridge"),
                           [f"linked{i}" for i in range(4*len(names))])

    def test_wrong_linked_call_preserves_output(self):
        self.src = ROOT / "examples/mask.kn"
        self.spec = ROOT / "examples/specs/mask.kn"
        self.out.write_bytes(b"previous")
        for cpu, system in (("x86_64", "windows"), ("aarch64", "macos")):
            linker = builder.SYSTEMS[system]
            build = linker.build

            def redirect(work, arch, obj, exe, arity):
                build(work, arch, obj, exe, arity)
                image = bytearray(exe.read_bytes())
                module = (work / "module.kpm").read_bytes()
                region = desktop_bridge.check(image, module, arch, system)
                image[region.call + int(arch == "x86_64")] ^= 1
                self.assertEqual(image.count(module), 1)
                exe.write_bytes(image)

            with patch.object(linker, "build", redirect), self.assertRaisesRegex(ValueError, "desktop call"):
                builder.build(self.src, self.spec, self.out, f"{cpu}-{system}", FLAGS, word_proof=True)
            self.assertEqual(self.out.read_bytes(), b"previous")

    def test_linked_certificate(self):
        self.src = ROOT / "examples/mask.kn"
        self.spec = ROOT / "examples/specs/mask.kn"
        cmd = [sys.executable, "-B", "-m", "tools.word_replay", "--spec", self.spec]
        modules = []
        for cpu in MACHINES:
            target = self.work / cpu
            self.release(f"{cpu}-windows", *FLAGS, output=target)
            cmd += ["--windows-image", target]
            path = self.work / (cpu + ".kpm")
            path.write_bytes(self.compile_module(cpu, arity=3))
            modules.append(path)
        proof = self.work / "Linked.lean"
        result = invoke(*cmd, "--certificate", proof, *modules)
        rows = json.loads(result.stdout)["modules"]
        for i, (row, cpu) in enumerate(zip(rows, MACHINES, strict=True)):
            self.assertEqual((row["cpu"], row["system"]), (cpu, "windows"))
            self.assertIn(f"#print axioms linked{i}", proof.read_text())
            self.assertLessEqual(row["bridge_end"], row["module_start"])
        proof.unlink()
        invoke(*cmd, "--certificate", proof, *reversed(modules), status=1)
        self.assertFalse(proof.exists())

    def release(self, target, *flags, output=None, status=0):
        return invoke(*RELEASE, self.src, "--target", target, "--spec", self.spec,
                      *flags, "-o", output or self.out, status=status)

    def checksum(self, path):
        data = path.read_bytes()
        self.assertEqual(data[-8:-4], b"KRN1")
        self.assertEqual(int.from_bytes(data[-4:], "little"), crc32c(data[:-4]))
        invoke(KERN, "audit", path)
        return data

    def test_query_table_and_list_release_parity(self):
        self.spec = ROOT / "examples/specs/prices.kn"
        for cpu in MACHINES:
            for system in ("linux", "windows", "macos"):
                target = f"{cpu}-{system}"
                with self.subTest(target=target):
                    self.src = ROOT / "examples/prices.kn"
                    self.release(target, *FLAGS)
                    reference = self.out.read_bytes()
                    for name in ("rates", "totals"):
                        self.src = ROOT / f"examples/{name}.kn"
                        self.release(target, *FLAGS)
                        self.assertEqual(self.out.read_bytes(), reference)

    def test_profile_release_parity(self):
        self.spec = ROOT / "examples/specs/profile.kn"
        plain = self.src
        plain.write_text("list xs{0 8 8 5 5 0 0} fn main(i)=if 0<=i<len(xs){xs[i]}else{-1}")
        for cpu in MACHINES:
            for system in ("linux", "windows", "macos"):
                target = f"{cpu}-{system}"
                with self.subTest(target=target):
                    self.src = plain
                    self.release(target, *FLAGS)
                    reference = self.out.read_bytes()
                    self.src = ROOT / "examples/profile.kn"
                    self.release(target, *FLAGS)
                    self.assertEqual(self.out.read_bytes(), reference)

    def test_word_proof_release(self):
        self.spec = ROOT / "examples/specs/mask.kn"
        for cpu in MACHINES:
            self.src = ROOT / f"examples/ports/mask-{cpu}.kn"
            invoke(KERN, "build", self.src, "--target", cpu, "--module", "--spec", self.spec,
                   *FLAGS, "-o", self.module)
            module = self.module.read_bytes()
            for system in ("linux", "windows", "macos"):
                self.release(f"{cpu}-{system}", "--word-proof", *FLAGS)
                image = self.out.read_bytes()
                if system != "linux":
                    self.assertEqual(image.count(module), 1)
                    continue
                verify_linux_frame(image, module, cpu)
                prefix = ["qemu-aarch64-static"] if cpu == "aarch64" else []
                self.assertEqual(invoke(*prefix, self.out, "43", "40", "1").stdout, b"41\n")
                for pos in (0, 18, 24, 176, 176 + len(module) - 41):
                    altered = bytearray(image)
                    altered[pos] ^= 1
                    with self.assertRaises(ValueError):
                        verify_linux_frame(altered, module, cpu)

    def test_word_proof_prediction_release(self):
        self.spec = ROOT / "examples/specs/predict.kn"
        for cpu in MACHINES:
            self.src = ROOT / f"examples/ports/predict-{cpu}.kn"
            invoke(KERN, "build", ROOT / "examples/predict.kn", "--target", cpu,
                   "--strict", "--module", "--spec", self.spec, "-o", self.module)
            portable = self.module.read_bytes()
            for system in ("linux", "windows", "macos"):
                with self.subTest(cpu=cpu, system=system):
                    self.release(f"{cpu}-{system}", "--word-proof")
                    image = self.out.read_bytes()
                    if system == "linux":
                        verify_linux_frame(image, portable, cpu)
                    else:
                        self.assertEqual(image.count(portable), 1)

    def test_word_proof_branch_release(self):
        self.spec = ROOT / "examples/specs/odd.kn"
        half = 1 << 62
        for cpu in MACHINES:
            self.src = ROOT / f"examples/ports/odd-{cpu}.kn"
            self.release(f"{cpu}-linux", "--word-proof")
            prefix = ["qemu-aarch64-static"] if cpu == "aarch64" else []
            for x in (LOW, -half-1, -half, -1, 0, half-1, half, HIGH):
                result = int(invoke(*prefix, self.out, str(x)).stdout)
                self.assertEqual(result, (2*x+1-LOW) % (1 << 64) + LOW)

    def test_monitored_release(self):
        for filename, rule, inputs, answer in (
                ("sensors", "median", (LOW, HIGH, -7), -7),
                ("protected", "protected", (HIGH,), HIGH)):
            self.src = ROOT / f"examples/{filename}.kn"
            self.spec = ROOT / f"examples/specs/{rule}.kn"
            for cpu in MACHINES:
                self.release(f"{cpu}-linux", "--word-proof")
                prefix = ["qemu-aarch64-static"] if cpu == "aarch64" else []
                self.assertEqual(int(invoke(*prefix, self.out, *map(str, inputs)).stdout), answer)

    def test_unsupported_word_proof_preserves_destination(self):
        # Calls are still outside the replay grammar.
        self.src.write_text("fn identity(x) = x fn main(x) = identity(x)")
        self.release("x86_64-linux", *FLAGS)
        self.out.write_bytes(b"previous")
        for target in ("x86_64-linux", "aarch64-macos", "x86_64-windows"):
            self.release(target, "--word-proof", *FLAGS, status=1)
            self.assertEqual(self.out.read_bytes(), b"previous")

    def compile_module(self, cpu, *, arity=1):
        invoke(KERN, "build", self.src, "--target", cpu, "--module", "--spec", self.spec,
               *FLAGS, "-o", self.module)
        data = self.checksum(self.module)
        magic, machine, count, entry, size, stack = struct.unpack_from("<4sIIIQQ", data)
        self.assertEqual((magic, machine, count, size), (b"KPM1", MACHINES[cpu][0], arity, len(data)))
        self.assertTrue(32 <= entry < size - 8)
        self.assertTrue(0 < stack <= 1 << 20)
        if cpu == "aarch64":
            self.assertEqual((entry | size) % 4, 0)
        return data

    def test_release_formats_and_repeatability(self):
        for cpu, (elf, pe, mach) in MACHINES.items():
            module = self.compile_module(cpu)
            for system in ("linux", "windows", "macos"):
                target = f"{cpu}-{system}"
                with self.subTest(target=target):
                    self.release(target, *FLAGS)
                    image = self.out.read_bytes()
                    self.assertTrue(os.access(self.out, os.X_OK))
                    if system == "linux":
                        self.assertEqual(image[:7], b"\x7fELF\x02\x01\x01")
                        self.assertEqual(struct.unpack_from("<HH", image, 16), (3, elf))
                        self.checksum(self.out)
                    elif system == "windows":
                        self.assertEqual(image[:2], b"MZ")
                        offset, = struct.unpack_from("<I", image, 60)
                        self.assertEqual(struct.unpack_from("<4sH", image, offset), (b"PE\0\0", pe))
                        self.assertEqual(struct.unpack_from("<H", image, offset + 24), (0x20b,))
                        self.assertEqual(image.count(module), 1)
                    else:
                        self.assertEqual(struct.unpack_from("<II4xI", image), (0xfeedfacf, mach, 2))
                        self.assertEqual(image.count(module), 1)
                    other = self.work / "second build"
                    self.release(target, *FLAGS, output=other)
                    self.assertEqual(other.read_bytes(), image)

    def test_module_audit(self):
        for cpu in MACHINES:
            data = self.compile_module(cpu)
            for offset in (8, 32, len(data) - 1):
                with self.subTest(cpu=cpu, bit_flip=offset):
                    damaged = bytearray(data)
                    damaged[offset] ^= 1
                    self.module.write_bytes(damaged)
                    self.assertIn(b"E48", invoke(KERN, "audit", self.module, status=1).stderr)
            # A matching CRC cannot make a malformed header valid.
            fields = [(4, 0), (8, 33), (12, 31), (12, len(data) - 8),
                      (16, len(data) - 1), (24, (1 << 20) + 1)]
            if cpu == "aarch64":
                fields.append((12, 33))
            for offset, value in fields:
                with self.subTest(cpu=cpu, field=offset, value=value):
                    damaged = bytearray(data)
                    struct.pack_into("<I", damaged, offset, value)
                    struct.pack_into("<I", damaged, len(data) - 4, crc32c(damaged[:-4]))
                    self.module.write_bytes(damaged)
                    self.assertIn(b"E48", invoke(KERN, "audit", self.module, status=1).stderr)

    def test_module_requires_pure_spec_build(self):
        original = self.compile_module("x86_64")
        spec = ("--spec", self.spec)
        invalid = [(), ("--strict", "--laws", self.spec)]
        for option in ("--raw", "--io", "--parallel", "--map", "--io --net", "--io --workers"):
            invalid.append((*spec, *option.split()))
        for flags in invalid:
            with self.subTest(flags=flags):
                result = invoke(KERN, "build", self.src, "--module", *flags,
                                "-o", self.module, status=1)
                self.assertIn(b"E51", result.stderr)
                self.assertEqual(self.module.read_bytes(), original)
        for verb in ("check", "smt", "symbols"):
            invoke(KERN, verb, self.src, "--module", *spec, status=1)
        invoke(KERN, "build", self.src, "--module", "--module", *spec, "-o", self.module, status=1)
        self.assertEqual(self.module.read_bytes(), original)

    def test_failed_releases_preserve_artifact_and_inputs(self):
        self.release("x86_64-linux", *FLAGS)
        original = self.out.read_bytes()
        for path in (self.src, self.spec):
            before = path.read_bytes()
            alias = path.with_suffix(".link")
            alias.hardlink_to(path)
            for output in (path, alias):
                result = self.release("x86_64-windows", output=output, status=1)
                self.assertIn(b"overwrite an input", result.stderr)
                self.assertTrue(output.samefile(path))
                self.assertEqual(path.read_bytes(), before)
        for relation, error in (("out != x", b"E34"), ("out == x || out == 0", b"E69")):
            self.spec.write_text("spec(x) = " + relation)
            for system in ("macos", "windows", "linux"):
                with self.subTest(system=system, relation=relation):
                    result = self.release("aarch64-" + system, status=1)
                    self.assertIn(error, result.stderr)
                    self.assertEqual(self.out.read_bytes(), original)

    def test_cli_boundaries(self):
        self.release("x86_64-linux", *FLAGS)
        # Link the portable macOS main to a real Kern module using the Linux ABI.
        obj, arity = module_object(self.work, self.src, self.spec, "x86_64", "linux", FLAGS)
        host = self.work / "host"
        invoke(*CLANG, f"-DKERN_ARITY={arity}", HERE / "macos/host.c", obj, "-o", host)
        for exe in (self.out, host):
            for value in (str(LOW), str(HIGH), "-1", "-0", "0", "65", "0" * 100 + "17"):
                with self.subTest(exe=exe, value=value):
                    self.assertEqual(invoke(exe, value).stdout, f"{int(value)}\n".encode())
            for args in ((), ("1", "2"), ("",), ("-",), ("+1",), (" 1",), ("1 ",),
                         ("0x1",), ("1a",), ("١",), (str(LOW - 1),), (str(HIGH + 1),), ("9" * 500,)):
                with self.subTest(exe=exe, args=args):
                    self.assertEqual(invoke(exe, *args, status=64).stdout, b"")
        module = self.module.read_bytes()
        image = bytearray(host.read_bytes())
        self.assertEqual(image.count(module), 1)
        image[image.index(module) + len(module) - 1] ^= 1
        host.write_bytes(image)
        self.assertEqual(invoke(host, "7", status=65).stdout, b"")

    def test_windows_command_line(self):
        invoke(*CLANG, HERE / "windows/test_host.c", "-o", self.out)
        invoke(self.out)


if __name__ == "__main__":
    unittest.main()
