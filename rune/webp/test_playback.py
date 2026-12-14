"""Check whole WebP files, playback boundaries and request limits."""

import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from rune.animated import protocol, replay
from rune.harness import TARGETS
from rune.webp import fixtures as f
from rune.webp.build import compile_task
from rune.webp.cases import cases, stills
from rune.webp.replay_webp import STATS


class Playback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.commands = {}
        for arch, prefix in TARGETS:
            exe = Path(directory.name) / arch
            compile_task(exe, arch)
            cls.commands[arch] = [*prefix, exe]

    def test_reference(self):
        for arch, command in self.commands.items():
            with self.subTest(arch=arch):
                self.assertEqual(replay.check({"webp": command}, cases()), STATS)

    def test_timing(self):
        data = (f.FIXTURES / "simple.webp").read_bytes()
        duration = f.report()["images"][0]["ends"][-1]
        for t, index, deadline, pixel in (
            (-1, 0, 0.1, f.RED),
            (0.1, 1, 0.2, f.HIDDEN),
            (0.2, 2, duration, f.BLUE),
            (duration, 0, duration + 0.1, f.RED),
            (2 * duration, 2, None, f.BLUE),
        ):
            for arch, command in self.commands.items():
                with self.subTest(time=t, arch=arch):
                    output = subprocess.check_output(
                        command, input=protocol.pack(data, 2, (t,)), timeout=10
                    )
                    self.assertEqual(
                        protocol.frame(output), (2, 1, 3, index, deadline, pixel * 2)
                    )

    def test_extended_still(self):
        _, data, image = next(stills())
        header = f.chunk(b"VP8X", bytes(4) + f.u24(image.w - 1) + f.u24(image.h - 1))
        extended = f.chunk(
            b"RIFF", b"WEBP" + header + data[12:] + f.chunk(b"TEST", b"abc")
        )
        for arch, command in self.commands.items():
            with self.subTest(arch=arch):
                output = subprocess.check_output(
                    command, input=protocol.pack(extended, 0, (10,)), timeout=10
                )
                self.assertEqual(
                    protocol.frame(output), (image.w, image.h, 1, 0, None, image.rgba)
                )

    def test_truncated_frames_and_bad_requests(self):
        data = (f.FIXTURES / "simple.webp").read_bytes()
        packet = protocol.pack(data, 1, (0,))
        requests = [
            protocol.pack(data),
            packet + b"x",
            packet[:-1],
            protocol.pack(data, 1, (0, 1)),
            packet[:-8] + protocol.TIME.pack(float("nan")),
        ]
        for end in range(12, len(data)):
            if data[end : end + 4] != b"ANMF":
                requests.append(protocol.pack(f.chunk(b"RIFF", data[8:end]), 1, (0,)))
        for arch, command in self.commands.items():
            with self.subTest(arch=arch):
                probes = (
                    ("webp", str(i), request, None)
                    for i, request in enumerate(requests)
                )
                self.assertEqual(
                    replay.check({"webp": command}, probes)["rejected"], len(requests)
                )


if __name__ == "__main__":
    unittest.main()
