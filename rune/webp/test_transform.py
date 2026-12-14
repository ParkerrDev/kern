"""Invert independently encoded WebP lossless transforms on both CPU families."""

import random
import struct
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from rune.harness import TARGETS
from rune.paint.build import build

HEADER = struct.Struct("<8I")
PROBE = """task {
  buf header[32];
  buf pixels[16777216];
  buf maps[8389632];
"""
ENTRY = """
  proc main() {
    var off = 0;
    while off < len(header) {
      let n = read(0, header, off, len(header) - off);
      if n == 0 { return 64; }
      off = off + n;
    }
    let np = load32(header,24);
    let nm = load32(header,28);
    if np > len(pixels) || nm > len(maps) { return 64; }
    off = 0;
    while off < np {
      let n = read(0, pixels, off, np - off);
      if n == 0 { return 64; }
      off = off + n;
    }
    off = 0;
    while off < nm {
      let n = read(0, maps, off, nm - off);
      if n == 0 { return 64; }
      off = off + n;
    }
    let w = load32(header,4);
    let h = load32(header,8);
    if inverse(load32(header,0), w, h, load32(header,12),
               load32(header,16), load32(header,20)) != 0 { return 64; }
    write(1, pixels, 0, w * h * 4);
    return 0;
  }
}
"""


def packet(kind, w, h, bits, pixels, table=b"", colors=0, offset=3):
    maps = bytes([0xD7]) * offset + table
    return (
        HEADER.pack(kind, w, h, bits, offset, colors, len(pixels), len(maps))
        + pixels
        + maps
    )


def predict(mode, left, top, corner, right):
    if mode == 0:
        return (0, 0, 0, 255)
    if mode <= 4:
        return (left, top, right, corner)[mode - 1]
    if mode == 11:
        estimate = [a + b - c for a, b, c in zip(left, top, corner, strict=True)]
        return min(
            (top, left),
            key=lambda v: sum(abs(a - b) for a, b in zip(v, estimate, strict=True)),
        )

    def channel(lft, above, tl, tr):
        mean = (lft + above) // 2
        value = {
            5: ((lft + tr) // 2 + above) // 2,
            6: (lft + tl) // 2,
            7: mean,
            8: (tl + above) // 2,
            9: (above + tr) // 2,
            10: ((lft + tl) // 2 + (above + tr) // 2) // 2,
            12: lft + above - tl,
            13: mean + int((mean - tl) / 2),
        }[mode]
        return min(255, max(0, value))

    return map(channel, left, top, corner, right)


def residuals(w, bits, table, rgba):
    cols = 1 + ((w - 1) >> bits)
    pixels = list(struct.iter_unpack("4B", rgba))
    data = bytearray()
    for i, pixel in enumerate(pixels):
        y, x = divmod(i, w)
        if i == 0:
            pred = (0, 0, 0, 255)
        elif y == 0:
            pred = pixels[i - 1]
        elif x == 0:
            pred = pixels[i - w]
        else:
            tile = (y >> bits) * cols + (x >> bits)
            right = pixels[i - w + 1] if x + 1 < w else pixels[y * w]
            pred = predict(
                table[4 * tile + 1],
                pixels[i - 1],
                pixels[i - w],
                pixels[i - w - 1],
                right,
            )
        data.extend((a - b) % 256 for a, b in zip(pixel, pred, strict=True))
    return data


class Transform(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        source = PROBE + Path(__file__).with_name("transform.kn").read_text() + ENTRY
        cls.commands = {}
        for cpu, runner in TARGETS:
            binary = Path(temp.name) / cpu
            build(source, cpu, binary)
            cls.commands[cpu] = (*runner, binary)

    def check(self, data, expected=None):
        for cpu, command in self.commands.items():
            with self.subTest(cpu=cpu):
                result = subprocess.run(
                    command, check=False, input=data, capture_output=True, timeout=10
                )
                self.assertEqual(result.stderr, b"")
                self.assertEqual(result.returncode, 64 if expected is None else 0)
                self.assertEqual(result.stdout, expected or b"")

    def test_predictors(self):
        rng = random.Random(9649)
        for w, h, bits in [
            (1, 1, 2),
            (1, 9, 2),
            (9, 1, 2),
            (20, 14, 2),
            (9, 7, 9),
            (513, 3, 9),
        ]:
            rgba = rng.randbytes(w * h * 4)
            tiles = (1 + ((w - 1) >> bits)) * (1 + ((h - 1) >> bits))
            table = b"".join(bytes((21, (11 + i) % 14, 23, 127)) for i in range(tiles))
            with self.subTest(w=w, h=h, bits=bits):
                data = residuals(w, bits, table, rgba)
                self.check(packet(0, w, h, bits, data, table), rgba)
        for mode in (3, 5, 9, 10):
            with self.subTest(right_edge=mode):
                rgba = rng.randbytes(2 * 9 * 4)
                table = bytes((0, mode, 0, 255)) * 3
                data = residuals(2, 2, table, rgba)
                self.check(packet(0, 2, 9, 2, data, table), rgba)

    def test_select_tie(self):
        # Equal total errors with different channels must choose the top pixel.
        table = bytes((0, 11, 0, 255))
        rgba = bytes.fromhex("00000000 00010000 01000000 00010000")
        self.check(packet(0, 2, 2, 2, residuals(2, 2, table, rgba), table), rgba)

    def test_subtract_green(self):
        rgba = b"".join(bytes((v, v ^ 137, 255 - v, v ^ 73)) for v in range(256))
        encoded = bytearray(rgba)
        for i in range(0, len(rgba), 4):
            encoded[i] = (rgba[i] - rgba[i + 1]) % 256
            encoded[i + 2] = (rgba[i + 2] - rgba[i + 1]) % 256
        self.check(packet(2, 16, 16, 0, encoded), rgba)

    def test_color_coefficients(self):
        rng = random.Random(50)
        w, h = 65, 67
        rgba = rng.randbytes(w * h * 4)
        table = rng.randbytes(17 * 17 * 4)
        coefficients = list(struct.iter_unpack("4b", table))
        encoded = bytearray()
        for i, (r, g, b, a) in enumerate(struct.iter_unpack("4b", rgba)):
            y, x = divmod(i, w)
            rb, gb, gr, _ = coefficients[y // 4 * 17 + x // 4]
            encoded.extend(
                (
                    (r - gr * g // 32) % 256,
                    g % 256,
                    (b - gb * g // 32 - rb * r // 32) % 256,
                    a % 256,
                )
            )
        self.check(packet(1, w, h, 2, encoded, table), rgba)

    def test_palette_padding_and_out_of_range(self):
        rng = random.Random(321)
        for colors, bits in [
            (1, 3),
            (2, 3),
            (3, 2),
            (4, 2),
            (5, 1),
            (16, 1),
            (17, 0),
            (256, 0),
        ]:
            palette = rng.randbytes(colors * 4)
            deltas = bytes(
                (a - b) % 256
                for a, b in zip(palette, bytes(4) + palette[:-4], strict=True)
            )
            group = 1 << bits
            depth = 8 // group
            for w in (1, 19):
                h = 4
                data, rgba = bytearray(), bytearray()
                for _ in range(h):
                    indices = [rng.randrange(1 << depth) for _ in range(w)]
                    for index in indices:
                        rgba.extend(palette[4 * index : 4 * index + 4] or bytes(4))
                    for start in range(0, w, group):
                        padded = (
                            indices[start : start + group] + [(1 << depth) - 1] * group
                        )[:group]
                        green = sum(i << (j * depth) for j, i in enumerate(padded))
                        data.extend((255, green, 255, 255))
                with self.subTest(colors=colors, w=w):
                    self.check(packet(3, w, h, bits, data, deltas, colors), rgba)

    def test_rejects(self):
        for mode in (14, 15, 255):
            self.check(packet(0, 2, 2, 2, bytes(16), bytes((0, mode, 0, 0))))
        for args in [
            (0, 0, 1, 2, 0, 0),
            (0, 1, 1, 1, 0, 0),
            (1, 1, 1, 10, 0, 0),
            (1, 5, 4, 2, 8389628, 0),
            (2, 2048, 2049, 0, 0, 0),
            (2, 2**32 - 1, 2**32 - 1, 0, 0, 0),
            (3, 1, 1, 3, 0, 0),
            (3, 1, 1, 0, 0, 257),
            (3, 1, 1, 1, 0, 4),
            (3, 1, 1, 2, 8389628, 4),
            (4, 1, 1, 2, 0, 0),
        ]:
            with self.subTest(args=args):
                self.check(HEADER.pack(*args, 0, 0))


if __name__ == "__main__":
    unittest.main()
