"""Compare whole cache packets, shared frame views and actual Paint draws."""

import subprocess
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from rune.animated import gif_capture as gif
from rune.animated import protocol as wire
from rune.harness import TARGETS
from rune.mips.build import COMPACT, compile_mips
from rune.mips.scene import prepare
from rune.paint.build import build, renderer
from rune.paint.scene import pack
from rune.paint.scenes import _paint, _scene
from rune.playback import cases, protocol, replay
from rune.playback.build import compile_task, source
from rune.webp.cases import stills


class Playback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.work = Path(directory.name)
        cls.commands = {}
        for cpu, prefix in TARGETS:
            decoder = cls.work / cpu
            compile_task(decoder, cpu)
            cls.commands[cpu] = [*prefix, decoder]

    def test_pinned(self):
        for cpu, cmd in self.commands.items():
            total = [0, 0, 0, 0, 0]
            for name, request, expected in cases.cases():
                with self.subTest(cpu=cpu, name=name):
                    r = subprocess.run(
                        cmd, input=request, check=False, capture_output=True, timeout=20
                    )
                    self.assertEqual(r.stderr, b"")
                    replay.verify(name, expected, r.stdout, r.returncode)
                    if expected is None:
                        total[1] += 1
                        continue
                    cache = protocol.unpack(r.stdout)
                    total[0] += 1
                    total[4] += len(cache.samples)
                    if name.endswith("/all"):
                        total[2] += len(cache.ids)
                        total[3] += len(cache.ids) * len(cache.layout)
                    for frame in cache.ids:
                        for level in cache.texture(frame).levels:
                            self.assertTrue(level.pixels.readonly)
                            self.assertIs(level.pixels.obj, r.stdout)
            self.assertEqual(total, [186, 46, 176, 801, 548])

    def test_stills(self):
        for name, data, frame in stills():
            for cpu, cmd in self.commands.items():
                with self.subTest(cpu=cpu, name=name):
                    result = subprocess.check_output(
                        cmd, input=wire.pack(data, 0, (0, 1)), timeout=20
                    )
                    cache = protocol.unpack(result)
                    self.assertEqual(cache.samples, ((0, None),) * 2)
                    self.assertEqual(cache.ids, (0,))
                    self.assertEqual(cache.layout[0], (frame.w, frame.h, 0))

    def test_capacity(self):
        # Four levels require 172 bytes at 8x4. Confirm exact fit, then
        # fail on the final mip of frame two without leaking the first.
        clip = gif.screen(8, 4) + gif.frame(1, b"\1") * 2 + b";"
        for capacity in (344, 343):
            code = source().replace(
                f"buf bank[{protocol.BANK}]", f"buf bank[{capacity}]"
            )
            decoder = self.work / f"bank{capacity}"
            build(code, "x86_64", decoder)
            run = subprocess.run(
                [decoder],
                input=wire.pack(clip),
                check=False,
                capture_output=True,
                timeout=5,
            )
            if capacity == 344:
                self.assertEqual(len(protocol.unpack(run.stdout).pixels), 344)
            else:
                self.assertEqual(
                    (run.returncode, run.stdout, run.stderr), (64, b"", b"")
                )
            request = wire.pack(clip, 1, [100.0] * wire.MAX_TIMES)
            cache = protocol.unpack(
                subprocess.check_output([decoder], input=request, timeout=10)
            )
            self.assertEqual(cache.ids, (1,))
            self.assertEqual(cache.samples, ((1, None),) * wire.MAX_TIMES)
            self.assertEqual(len(cache.pixels), 172)
            with self.assertRaises(KeyError):
                cache.texture(0)

    def test_max_frames(self):
        block = gif.frame(1, b"\1")
        body = gif.screen(1, 1) + block * wire.MAX_FRAMES
        cmd = self.commands["x86_64"]
        reply = subprocess.check_output(cmd, input=wire.pack(body + b";"), timeout=15)
        cache = protocol.unpack(reply)
        self.assertEqual(cache.ids, tuple(range(wire.MAX_FRAMES)))
        self.assertEqual(len(cache.pixels), wire.MAX_FRAMES * 4)
        run = subprocess.run(
            cmd,
            input=wire.pack(body + block + b";"),
            check=False,
            capture_output=True,
            timeout=10,
        )
        self.assertEqual((run.returncode, run.stdout, run.stderr), (64, b"", b""))

    def test_bad_reply(self):
        _, data, _, _, times, _ = next(
            row for row in gif.examples() if len(row[4]) == 2
        )
        packet = subprocess.check_output(
            self.commands["x86_64"], input=wire.pack(data, 1, times), timeout=5
        )
        table = protocol.HEADER.size + 16 + 32
        for bad in (
            packet[:-1],
            packet + b"x",
            packet[:table] + bytes(8) + packet[table + 8 :],
            packet[:24] + bytes(8) + packet[32:],
            b"KAG1" + packet[4:],
            bytearray(packet),
        ):
            with self.assertRaises(ValueError):
                protocol.unpack(bad)

    def test_paint(self):
        for cpu, prefix in TARGETS:
            paint = self.work / "paint"
            build(renderer(compact=True, pages=True)[0], cpu, paint)
            for name, data, w, h, _, hashes in gif.examples():
                reply = subprocess.check_output(
                    self.commands[cpu], input=wire.pack(data), timeout=10
                )
                cache = protocol.unpack(reply)
                box = (0, 0, w, h)
                draw = _paint(7, box, params=(0, 4, 0), fill=(0, 0, 0, 1), clip=box)
                scene = _scene(dict(draw, texture="clip"), size=(w, h))
                for i, expected in enumerate(hashes):
                    with self.subTest(cpu=cpu, name=name, frame=i):
                        scene["textures"] = {"clip": cache.texture(i)}
                        ready = prepare(scene, None, side=COMPACT, pages=True)
                        rgba = subprocess.check_output(
                            [*prefix, paint],
                            input=pack(ready, compact=True),
                            timeout=10,
                        )
                        self.assertEqual(sha256(rgba).hexdigest(), expected)

    def test_scaled_draws(self):
        mips = self.work / "mips"
        compile_mips(mips, "x86_64", COMPACT)
        for _, data, frame in stills():
            raw = {"width": frame.w, "height": frame.h, "data": frame.rgba}
            packet = subprocess.check_output(
                self.commands["x86_64"], input=wire.pack(data), timeout=10
            )
            chain = protocol.unpack(packet).texture(0)
            for w, h, flags, side in (
                (1, 1, 0, 512),
                (1, 1, 4, 8),
                (3, 2, 0, 512),
                (300, 1, 0, 64),
            ):
                draw = _paint(7, (0, 0, w, h), params=(0, flags, 0), fill=(0, 0, 0, 1))
                scene = _scene(dict(draw, texture="clip"), size=(w, h))
                expected = prepare(
                    dict(scene, textures={"clip": raw}), [mips], side=side
                )
                self.assertEqual(
                    prepare(dict(scene, textures={"clip": chain}), None, side=side),
                    expected,
                )


if __name__ == "__main__":
    unittest.main()
