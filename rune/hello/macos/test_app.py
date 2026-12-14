"""Exercise the AppKit bundle's embedded code on Linux with a Mac SDK."""
import plistlib
import struct
import tempfile
import unittest
from pathlib import Path

from rune.hello.macos.build import prepare
from rune.hello.macos.link import link
from tests import desktop_abi


class AppKit(unittest.TestCase):
    def test_linked_scene(self):
        for cpu in ("x86_64", "aarch64"):
            with self.subTest(cpu=cpu), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                prepare(work, cpu)
                app = work / "Lights.app"
                link(work, app)
                contents = app / "Contents"
                info = plistlib.loads((contents / "Info.plist").read_bytes())
                binary = contents / "MacOS" / info["CFBundleExecutable"]
                self.assertTrue(binary.stat().st_mode & 0o111)
                image = binary.read_bytes()
                self.assertIn(b"/AppKit.framework/", image)
                self.check_bridge(cpu, work, image)
                with self.assertRaises(FileExistsError):
                    link(work, app)
                self.assertEqual(image, binary.read_bytes())

    def check_bridge(self, cpu, work, image):
        obj = (work / "bridge.o").read_bytes()
        payload = (work / "module.kpm").read_bytes()
        # The first Mach-O section starts at kern_run. Recover its position
        # after linking by its distance to the start of the checked module.
        section = 32 + 72
        self.assertEqual(obj[section:section + 8], b"__text\0\0")
        text, = struct.unpack_from("<I", obj, section + 48)
        prefix = obj.index(payload, text) - text
        start = image.index(payload) - prefix
        code = image[start:start + prefix + len(payload)]
        self.assertEqual(code[:16], obj[text:text + 16])
        self.assertEqual(image.count(payload), 1)
        cases = [
            ((0, 0, 0, 1, 6, 145, 106), 0),
            ((0, 0, 0, 1, 6, 146, 106), 1),
            ((0, 0, 0, 1, 0, 146, 106), 1),
            ((1, 0, 0, 2, 0, 0, 0), 0),
            ((0, 0, 0, 3, 0, 0, 0), 1),
            ((1, 160000, 0, 4, 7, 0, 0), 1),
            ((1, 160000, 0, 4, 5, 0, 0), 180000),
            ((2, 0, 0, 0, 0, 0, 0), -(1 << 63)),
        ]
        abi = desktop_abi.DesktopABI()
        for args, expected in cases:
            abi.call(cpu, "macos", code, args, expected)
        damaged = bytearray(code)
        damaged[-1] ^= 1
        abi.call(cpu, "macos", bytes(damaged), cases[0][0], None, 65)

    def test_disagreeing_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            prepare(work, "aarch64")
            module = work / "module.kpm"
            payload = bytearray(module.read_bytes())
            payload[-1] ^= 1
            module.write_bytes(payload)
            app = work / "Lights.app"
            with self.assertRaisesRegex(ValueError, "link changed"):
                link(work, app)
            self.assertFalse(app.exists())


if __name__ == "__main__":
    unittest.main()
