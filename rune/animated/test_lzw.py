"""GIF code sequences that ordinary encoders seldom produce."""

import struct
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from rune.animated import gif_capture, protocol
from rune.animated.build import compile_task
from rune.harness import TARGETS


def image(w, h, raster):
    descriptor = struct.pack("<B4HB", 44, 0, 0, w, h, 0)
    return gif_capture.screen(w, h) + descriptor + raster + b";"


class Dictionary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.programs = {}
        for arch, prefix in TARGETS:
            exe = Path(directory.name) / arch
            compile_task(exe, arch, gif=True)
            cls.programs[arch] = (*prefix, exe)

    def check(self, data, expected=None):
        request = protocol.pack(data, 0, [0])
        for arch, command in self.programs.items():
            with self.subTest(arch=arch):
                result = subprocess.run(
                    command, check=False, input=request, capture_output=True, timeout=5
                )
                self.assertEqual(result.stderr, b"")
                if expected is None:
                    self.assertEqual((result.returncode, result.stdout), (64, b""))
                else:
                    self.assertEqual(result.returncode, 0)
                    palette = gif_capture.PALETTE
                    rgba = b"".join(
                        palette[3 * i : 3 * i + 3] + b"\xff" for i in expected
                    )
                    self.assertEqual(protocol.frame(result.stdout).rgba, rgba)

    def test_next_code_across_width_change_and_clear(self):
        # Each lookup names the phrase being constructed. Code 8 needs four bits.
        raster = gif_capture.pack_codes([4, 2, 6, 7, 8, 4, 1, 6, 5], 2, 1)
        self.check(image(13, 1, raster), [2] * 10 + [1] * 3)

    def test_full_dictionary_until_explicit_clear(self):
        # 4091 literals define codes 6 through 4095. The last and first
        # entries must both survive at 12 bits until the explicit clear.
        literals = [i % 4 for i in range(4091)]
        raster = gif_capture.pack_codes([4, *literals, 4095, 6, 4, 2, 5], 2, 255)
        self.check(image(64, 64, raster), literals + [1, 2, 0, 1, 2])

    def test_invalid_codes_and_output_lengths(self):
        for codes, width in [
            ([4, 6, 5], 1),
            ([4, 1, 7, 5], 2),
            ([4, 1, 2, 3, 4, 6, 5], 5),
            ([4, 1, 5], 2),
            ([4, 1, 2, 5], 1),
            ([4, 1, 6, 5], 2),
            ([4, 1, 2, 6, 5], 3),
            ([4, 1], 1),
        ]:
            with self.subTest(codes=codes):
                self.check(image(width, 1, gif_capture.pack_codes(codes, 2, 1)))

    def test_sub_blocks(self):
        raster = gif_capture.pack_codes([4, 3, 5], 2, 1)
        self.check(image(1, 1, raster), [3])
        self.check(image(1, 1, raster[:-1] + b"\x02ab\x00"), [3])
        for i in range(len(raster)):
            with self.subTest(prefix=i):
                self.check(image(1, 1, raster[:i]))
        self.check(image(1, 1, raster[:-1] + b"\x04a\x00"))
