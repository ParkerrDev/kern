"""Check APNG compositing, validation, frame boundaries and looping on both CPUs."""

import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from rune.animated import protocol, replay
from rune.apng import fixtures as f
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
                self.assertEqual(result["draws"], 34)
                self.assertEqual(result["rejected"], 58)
                self.assertEqual(result["pixels"], 1480)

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
