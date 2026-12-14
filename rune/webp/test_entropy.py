"""Hand-encoded VP8L images for references, color cache and entropy tiles."""

import subprocess
import unittest
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory

from rune.animated import protocol
from rune.harness import TARGETS
from rune.webp.build import compile_task
from rune.webp.fixtures import chunk
from rune.webp.test_codes import field, normal, simple

A = bytes((5, 13, 91, 255))
B = bytes((7, 13, 91, 255))


def image(w, h, bits):
    header = pack("<BI", 47, (w - 1) | ((h - 1) << 14) | (1 << 28))
    payload = int(bits[::-1], 2).to_bytes((len(bits) + 7) // 8, "little")
    return chunk(b"RIFF", b"WEBP" + chunk(b"VP8L", header + payload))


def green(*symbols, cache=0):
    # Literal green 13 has code 0. One extra symbol gets 1, two get 10 and 11.
    lengths = [0] * (280 + (1 << cache if cache else 0))
    lengths[13] = 1
    for value in symbols:
        lengths[value] = len(symbols)
    return normal({0: 1, 1: 2, 2: 2}, lengths)


def group(first, red, distance=0):
    return first + red + simple(91) + simple(255) + simple(distance)


def tiles(ids):
    # Four-pixel blocks. The entropy image itself has no cache or transforms.
    return "0010000" + group(simple(0, 1), simple(0)) + ids


def valid():
    pair = simple(5, 7)
    # Two literals, then length 10 and distance 2. The copy reads its own output.
    tree = group(green(262), pair, distance=4)
    yield "overlap", 4, 3, "000" + tree + "00011" + field(1, 2) + "1", (A + B) * 6
    # At width 3 the neighbor one row up and one column right is two pixels back.
    tree = group(green(261), pair, distance=3)
    yield "diagonal", 3, 3, "000" + tree + "000110", (A + B) * 4 + A
    # Code 120 is the last two-dimensional neighbor, eight left and seven up.
    tree = group(green(256), pair, distance=13)
    literals = "01" * 8 + "00" + "01" * 126
    bits = "000" + tree + literals + "1" + field(23, 5)
    yield "last-neighbor", 17, 8, bits, B * 8 + A + B * 126 + A
    # Distance code 121 is the first linear distance. Length 4096 is maximal.
    tree = group(green(279), simple(5), distance=13)
    bits = "000" + tree + "01" + field(1023, 10) + field(24, 5)
    yield "longest", 17, 241, bits, A * 4097

    # Both red values hash to slot zero with a one-bit cache. A copy of A
    # replaces B again, so a subsequent cache lookup must retrieve A.
    cached = "01" + field(1, 4) + "0"
    tree = group(green(280, cache=1), pair)
    yield "collision", 5, 1, cached + tree + "1001011", bytes(4) + A * 2 + B * 2
    tree = group(green(256, 280, cache=1), pair, distance=4)
    yield "copy-refresh", 4, 1, cached + tree + "000110111", A + B + A + A
    # The ARGB hash of (8,13,91,255) is 0xf77f392f, with high 11 bits 1979.
    tree = group(green(280 + 1979, cache=11), simple(8))
    bits = "01" + field(11, 4) + "0" + tree + "01"
    yield "wide-cache", 2, 1, bits, bytes((8, 13, 91, 255)) * 2

    first = group(simple(13), simple(5))
    second = group(simple(13), simple(7))
    bits = tiles("0110") + first + second
    yield "tile-edges", 5, 5, bits, (A * 4 + B) * 4 + B * 4 + A
    # A two-tile entropy map selects the first and last available code groups.
    bits = "0010000" + group(simple(0, 255), simple(0)) + "01" + first * 255 + second
    yield "last-group", 5, 1, bits, A * 4 + B
    # A six-pixel copy crosses the tile boundary. Select group 1 at column 7.
    first = group(green(260), simple(5), distance=1)
    bits = tiles("010") + first + second + "0110"
    yield "copy-across-tiles", 9, 1, bits, A * 7 + B + A

    # Apply the palette before undoing green subtraction. The single packed
    # green byte selects palette indices 0,1,0,1,1 in low-to-high order.
    table = simple(3, 4) + simple(1, 2) + simple(5, 6) + simple(0, 255) + simple(0)
    palette = "111" + field(1, 8) + "0" + table + "00011110"
    bits = "101" + palette + "000" + group(simple(26), simple(0))
    x, y = bytes((4, 3, 8, 255)), bytes((10, 7, 18, 255))
    yield "inverse-order", 5, 1, bits, x + y + x + y + y


def invalid():
    tree = group(green(256), simple(5), distance=1)
    yield "no-history", "000" + tree + "100"
    yield "distant", "000" + group(green(256), simple(5), distance=0) + "010"
    yield "overrun", "000" + group(green(258), simple(5), distance=1) + "01"
    yield "missing-extra", "000" + group(green(256), simple(5), distance=39) + "01"
    constant = group(simple(13), simple(5))
    yield "repeated-subtract-green", "101101000" + constant
    for width in (0, 12, 15):
        yield f"cache-{width}", "01" + field(width, 4) + "0" + constant


class Entropy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.programs = {}
        for arch, prefix in TARGETS:
            exe = Path(directory.name) / arch
            compile_task(exe, arch)
            cls.programs[arch] = (*prefix, exe)

    def check(self, name, w, h, bits, expected=None):
        request = protocol.pack(image(w, h, bits), 1, (0.0,))
        for arch, cmd in self.programs.items():
            with self.subTest(name=name, arch=arch):
                result = subprocess.run(
                    cmd, check=False, input=request, capture_output=True, timeout=5
                )
                self.assertEqual(result.stderr, b"")
                if expected is None:
                    self.assertEqual((result.returncode, result.stdout), (64, b""))
                else:
                    self.assertEqual(result.returncode, 0)
                    self.assertEqual(
                        protocol.frame(result.stdout),
                        protocol.Frame(w, h, 1, 0, None, expected),
                    )

    def test_images(self):
        for args in valid():
            self.check(*args)

    def test_invalid_images(self):
        for name, bits in invalid():
            self.check(name, 3, 1, bits)


if __name__ == "__main__":
    unittest.main()
