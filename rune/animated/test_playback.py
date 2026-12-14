"""Replay the checked-in results and compose selected GIF frames through Kern Paint."""

import math
import subprocess
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from rune.animated import cases, gif_capture, protocol, replay
from rune.animated.build import compile_task
from rune.harness import TARGETS
from rune.mips.build import COMPACT, compile_mips
from rune.mips.scene import prepare
from rune.paint.build import build, renderer
from rune.paint.scene import pack
from rune.paint.scenes import _paint, _scene


class Playback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.work = Path(directory.name)
        cls.commands = {}
        for arch, prefix in TARGETS:
            commands = {}
            for task in ("gif", "timing"):
                exe = cls.work / f"{arch}-{task}"
                compile_task(exe, arch, gif=task == "gif")
                commands[task] = [*prefix, exe]
            cls.commands[arch] = commands

    def test_references(self):
        for arch, commands in self.commands.items():
            with self.subTest(arch=arch):
                stats = replay.check(commands, cases.cases())
                self.assertEqual(stats["samples"], 2080)
                self.assertEqual(stats["draws"], 18)
                self.assertEqual(stats["rejected"], 37)

    def test_limits(self):
        head = b"GIF89a" + bytes(7)
        image = b"," + bytes(11)
        data = head + image * protocol.MAX_FRAMES
        times = [0.0] * (protocol.MAX_TIMES - 1) + [1e12]
        packet = protocol.pack(data, 1, times)
        for arch, commands in self.commands.items():
            with self.subTest(arch=arch):
                output = subprocess.check_output(
                    commands["timing"], input=packet, timeout=10
                )
                self.assertEqual(len(output), protocol.OUTPUT)
                ends, samples = protocol.unpack(output)
                self.assertEqual(len(ends), protocol.MAX_FRAMES)
                self.assertEqual(samples[0], (0, 0.1))
                self.assertEqual(samples[-1], (len(ends) - 1, None))
                extra = protocol.pack(data + image)
                replay.check(commands, [("timing", "frame limit", extra, None)])

    def test_paint(self):
        for arch, prefix in TARGETS:
            mips, paint = self.work / "mips", self.work / "paint"
            compile_mips(mips, arch, COMPACT)
            build(renderer(compact=True, pages=True)[0], arch, paint)
            for name, data, w, h, times, hashes in gif_capture.examples():
                box = (0, 0, w, h)
                draw = _paint(7, box, params=(0, 4, 0), fill=(0, 0, 0, 1), clip=box)
                scene = _scene(dict(draw, texture="clip"), size=(w, h))
                for t, expected in zip(times, hashes, strict=True):
                    with self.subTest(arch=arch, name=name, seconds=t):
                        result = subprocess.check_output(
                            self.commands[arch]["gif"],
                            input=protocol.pack(data, 1, (t,)),
                            timeout=10,
                        )
                        frame = protocol.frame(result)
                        scene["textures"] = {"clip": frame.texture()}
                        ready = prepare(
                            scene, [*prefix, mips], side=COMPACT, pages=True
                        )
                        packet = pack(ready, compact=True)
                        rgba = subprocess.check_output(
                            [*prefix, paint], input=packet, timeout=10
                        )
                        self.assertEqual(sha256(rgba).hexdigest(), expected)

    def test_bad_replies(self):
        ok = (
            protocol.RESULT.pack(b"KAR1", 2, 1)
            + protocol.TIME.pack(0.2)
            + protocol.TIME.pack(0.4)
        )
        for record in [
            (2, 1, 0.4),
            (0, 0, 0.0),
            (1, 1, 0.0),
            (1, 0, 0.5),
            (1, 2, 0.5),
            (0, 1, math.nan),
        ]:
            with self.assertRaises(ValueError):
                protocol.unpack(ok + protocol.SAMPLE.pack(*record))
        for t in [math.inf, -math.inf, math.nan]:
            with self.assertRaises(ValueError):
                protocol.pack(b"", 0, [t])
        with self.assertRaises(ValueError):
            protocol.unpack(ok + protocol.SAMPLE.pack(0, 1, 0.2) + b"x")
        for side in [0, 1, protocol.MAX_SIDE + 1]:
            with self.assertRaises(ValueError):
                protocol.frame(
                    protocol.REQUEST.pack(b"KAG1", side, 1, 1)
                    + protocol.SAMPLE.pack(0, 1, 0.5)
                )


if __name__ == "__main__":
    unittest.main()
