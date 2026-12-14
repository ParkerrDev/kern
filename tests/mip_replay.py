"""Verify that the public compact mip archive contains the six tested native builds."""

import json
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from struct import unpack_from
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path[0] = str(ROOT)
from native.stream.build import CPUS, TARGETS
from rune.mips.download import verify
from rune.mips.replay import digest

DOCS = ROOT / "docs"
ARCHIVE = DOCS / "downloads" / "mips.zip"


class Mips(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((DOCS / "mip-replay.json").read_bytes())
        with ZipFile(ARCHIVE) as archive:
            cls.files = {
                item.filename: archive.read(item) for item in archive.infolist()
            }
            cls.modes = {
                item.filename: item.external_attr >> 16 for item in archive.infolist()
            }
            if len(archive.namelist()) != len(cls.files):
                raise ValueError("duplicate archive member")

    def test_download(self):
        self.assertEqual(
            ARCHIVE.with_suffix(".sha256").read_text(),
            f"{digest(ARCHIVE.read_bytes())}  mips.zip\n",
        )
        verify(self.report, self.files)
        for target, (cpu, system) in TARGETS.items():
            name = f"{target}/mips" + (".exe" if system == "windows" else "")
            self.assertEqual(
                self.modes[name], 0o100644 if system == "windows" else 0o100755
            )
            image = self.files[name]
            if system == "linux":
                self.assertEqual(image[:6], b"\x7fELF\x02\x01")
                self.assertEqual(unpack_from("<H", image, 18)[0], CPUS[cpu])
            elif system == "windows":
                self.assertEqual(image[:2], b"MZ")
                (offset,) = unpack_from("<I", image, 60)
                machine = 0x8664 if cpu == "x86_64" else 0xAA64
                self.assertEqual(
                    unpack_from("<4sH", image, offset), (b"PE\0\0", machine)
                )
            else:
                machine = 0x01000007 if cpu == "x86_64" else 0x0100000C
                self.assertEqual(unpack_from("<II", image), (0xFEEDFACF, machine))

    def test_receipt_corruption(self):
        for key, value in (
            ("levels", 87),
            ("selections", 197),
            ("execution", "qemu"),
            ("module_sha256", "0" * 64),
        ):
            changed = deepcopy(self.report)
            changed["results"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(changed, self.files)
        changed = deepcopy(self.report)
        changed["results"][0] = changed["results"][1]
        with self.assertRaises(ValueError):
            verify(changed, self.files)

    def test_damaged_download(self):
        for name in (
            "sources.rgba",
            "mips.kn",
            "aarch64-windows/mips.exe",
            "x86_64-linux/mips",
        ):
            changed = self.files.copy()
            data = changed[name]
            changed[name] = bytes([data[0] ^ 1]) + data[1:]
            with self.subTest(name=name), self.assertRaises(ValueError):
                verify(self.report, changed)


if __name__ == "__main__":
    unittest.main()
