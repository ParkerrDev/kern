"""Check APNG compositing, validation, frame boundaries and looping on both CPUs."""

import subprocess
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zlib import compress

from rune.animated import protocol, replay
from rune.apng import colors, fixtures as f
from rune.apng.build import compile_task
from rune.apng.cases import PROGRAMS, cases
from rune.harness import TARGETS


class Playback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.commands = {}
        for arch, prefix in TARGETS:
            commands = {}
            for name in PROGRAMS:
                path = Path(directory.name) / f"{arch}-{name}"
                compile_task(path, arch, png_disposal=name == "png-disposal")
                commands[name] = [*prefix, path]
            cls.commands[arch] = commands

    def test_reference(self):
        for arch, commands in self.commands.items():
            with self.subTest(arch=arch):
                result = replay.check(commands, cases())
                self.assertEqual(result["draws"], 282)
                self.assertEqual(result["rejected"], 124)
                self.assertEqual(result["pixels"], 63152)

    def test_late_checksums(self):
        original, extended, *bad = f.late_checksums()
        for arch, programs in self.commands.items():
            for name, cmd in programs.items():
                with self.subTest(arch=arch, name=name):
                    def draw(image):
                        return subprocess.check_output(
                            cmd, input=protocol.pack(image, 1, (0,)), timeout=10
                        )

                    self.assertEqual(draw(original), draw(extended))
                    rows = [
                        (name, str(i), protocol.pack(image, 1, (0,)), None)
                        for i, image in enumerate(bad)
                    ]
                    self.assertEqual(replay.check(programs, rows)["rejected"], len(bad))

    def test_subframe_pitch(self):
        # The second row starts after 17 storage pixels in the pinned
        # decoder. Only 7 frame pixels precede it in the compact layout.
        data = dict(colors.containers())["color-2-8-1-0"]
        packet = protocol.pack(data, 1, (0.15,))
        i = 4 * (8 * 17 + 3)
        for arch, programs in self.commands.items():
            for name, rgba in (("apng", "000000ff"), ("png-disposal", "5295d8ff")):
                with self.subTest(arch=arch, name=name):
                    raw = subprocess.check_output(programs[name], input=packet, timeout=10)
                    frame = protocol.frame(raw)
                    self.assertEqual((frame.index, frame.rgba[i:i+4].hex()), (1, rgba))

    def test_maximum_adam7(self):
        # A complete 2048 px tile grid has 3,840 nonempty scanlines.
        # Its filter bytes would overflow the old RGBA8 inflation limit.
        n = 2048 * 2048 * 4
        raw = compress(bytes(n + 3840))
        full = f.Frame(2048, 2048, raw)
        data = colors.image(6, 8, 1, 2048, 2048, [full])
        expected = [2048, 2048, 1, 0, 0.1, sha256(bytes(n)).hexdigest()]
        packet = protocol.pack(data, 1, (0,))
        for arch, commands in self.commands.items():
            with self.subTest(arch=arch):
                replay.check(commands, [("apng", "maximum", packet, expected)])

    def test_plays(self):
        red = f.Frame(1, 1, f.raster(1, f.RED))
        data = f.animation(1, 1, red, red._replace(stream=f.raster(1, f.GREEN)))
        for arch, commands in self.commands.items():
            for t, i, deadline, color in (
                (-1, 0, 0.1, f.RED),
                (0.1, 1, 0.2, f.GREEN),
                (0.2, 0, 0.2 + 0.1, f.RED),
                (0.4, 1, None, f.GREEN),
            ):
                with self.subTest(arch=arch, time=t):
                    packet = protocol.pack(data, 2, (t,))
                    frame = protocol.frame(
                        subprocess.check_output(
                            commands["apng"], input=packet, timeout=10
                        )
                    )
                    self.assertEqual(
                        (frame.index, frame.deadline, frame.rgba), (i, deadline, color)
                    )

    def test_single_bit_corruption(self):
        data = dict(f.containers())["single"]
        for arch, commands in self.commands.items():
            with self.subTest(arch=arch):
                bad = (
                    (
                        "apng",
                        str(i),
                        protocol.pack(
                            data[:i] + bytes([v ^ (1 << (i % 8))]) + data[i + 1 :],
                            1,
                            (0,),
                        ),
                        None,
                    )
                    for i, v in enumerate(data)
                )
                self.assertEqual(replay.check(commands, bad)["rejected"], len(data))


if __name__ == "__main__":
    unittest.main()
