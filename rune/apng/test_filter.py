"""PNG inverse filters and Rune's straight-alpha APNG canvas operations."""

import hashlib
import random
import struct
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from rune.harness import TARGETS
from rune.paint.build import build

HEADER = struct.Struct("<11I")
PROBE = """task {
  buf header[44];
  buf inflated[16779264];
  buf canvas[16777216];
  var screen_w;
  var screen_h;
"""
ENTRY = """
  proc main() {
    var off = 0;
    while off < len(header) {
      let got = read(0, header, off, len(header) - off);
      if got == 0 { return 64; }
      off = off + got;
    }
    screen_w = load32(header, 0);
    screen_h = load32(header, 4);
    let size = load32(header, 8);
    let count = load32(header, 12);
    if size > len(canvas) || count > len(inflated) { return 64; }
    off = 0;
    while off < size {
      let got = read(0, canvas, off, size - off);
      if got == 0 { return 64; }
      off = off + got;
    }
    off = 0;
    while off < count {
      let got = read(0, inflated, off, count - off);
      if got == 0 { return 64; }
      off = off + got;
    }
    let status = apng_draw(count, load32(header,16), load32(header,20),
                            load32(header,24), load32(header,28), load32(header,32),
                            load32(header,36), load32(header,40));
    if status != 0 { return status; }
    write(1, canvas, 0, size);
    return 0;
  }
}
"""


def encode(rows, filters):
    data = bytearray()
    previous = bytes(len(rows[0]))
    for row, kind in zip(rows, filters, strict=True):
        data.append(kind)
        for i, value in enumerate(row):
            a = row[i - 4] if i >= 4 else 0
            b = previous[i]
            c = previous[i - 4] if i >= 4 else 0
            prediction = a + b - c
            nearest = min((a, b, c), key=lambda x: abs(x - prediction))
            data.append((value - (0, a, b, (a + b) // 2, nearest)[kind]) % 256)
        previous = row
    return data


def request(screen, canvas, rect, data, blend=0, dispose=0, remaining=0):
    header = HEADER.pack(
        *screen, len(canvas), len(data), *rect, blend, dispose, remaining
    )
    return header + canvas + data


class Filter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        source = PROBE + Path(__file__).with_name("filter.kn").read_text() + ENTRY
        cls.commands = {}
        for cpu, runner in TARGETS:
            binary = Path(directory.name) / cpu
            build(source, cpu, binary)
            cls.commands[cpu] = (*runner, binary)

    def check(self, packet, expected=None):
        for cpu, command in self.commands.items():
            with self.subTest(cpu=cpu):
                run = subprocess.run(
                    command, check=False, input=packet, capture_output=True, timeout=10
                )
                self.assertEqual(run.stderr, b"")
                if expected is None:
                    self.assertEqual((run.returncode, run.stdout), (64, b""))
                else:
                    self.assertEqual(run.returncode, 0)
                    if isinstance(expected, str):
                        self.assertEqual(
                            hashlib.sha256(run.stdout).hexdigest(), expected
                        )
                    else:
                        self.assertEqual(run.stdout, expected)

    def test_filters_and_edges(self):
        rng = random.Random(1234)
        for initial in range(5):
            tags = [initial, 0, 1, 2, 3, 4, 4]
            rows = [rng.randbytes(4 * 2048) for _ in tags]
            data = encode(rows, tags)
            shape = (2048, len(rows))
            self.check(
                request(shape, bytes(8192 * len(rows)), (0, 0, *shape), data),
                b"".join(rows),
            )

    def test_blend(self):
        # image 0.25.10 Rgba<u8>::blend over every pair of 8-bit alphas.
        canvas = bytearray()
        data = bytearray()
        for bg in range(256):
            data.append(0)
            blue = int(f"{bg:08b}"[::-1], 2)
            for fg in range(256):
                canvas.extend((0, 255, fg ^ bg, bg))
                data.extend((255, 0, blue, fg))
        packet = request((256, 256), canvas, (0, 0, 256, 256), data, blend=1)
        self.check(
            packet, "1c4174268e4fa1dc31969c65361dad2fcbd369d643850a76bf186ad5fd9159a5"
        )

    def test_rectangles_and_disposal(self):
        canvas = bytes(range(48))
        rows = [b"\xff\x00\x80\x00", b"\x10\xff\xfe\xff"]
        data = encode(rows, [4, 2])
        for dispose in range(3):
            for remaining in (0, 2):
                packet = request(
                    (4, 3), canvas, (3, 1, 1, 2), data, 0, dispose, remaining
                )
                expected = bytearray(canvas)
                if not remaining or dispose != 2:
                    for start, row in zip((28, 44), rows, strict=True):
                        expected[start : start + 4] = (
                            bytes(4) if remaining and dispose == 1 else row
                        )
                self.check(packet, expected)

    def test_malformed(self):
        canvas = bytes(16)
        rect = (0, 0, 2, 2)
        good = bytes(18)
        for invalid in (
            (1, 0, 2, 2),
            (0, 1, 2, 2),
            (0, 0, 0xFFFFFFFF, 0xFFFFFFFF),
            (0xFFFFFFFF, 0, 2, 2),
        ):
            self.check(request((2, 2), canvas, invalid, good))
        self.check(request((2, 2), canvas, (0, 0, 0, 2), bytes(2)))
        self.check(request((2, 2), canvas, (0, 0, 2, 0), b""))
        for screen in ((0, 2), (2, 0), (2049, 2), (2, 2049), (0xFFFFFFFF, 0xFFFFFFFF)):
            self.check(request(screen, canvas, rect, good))
        for data in (good[:-1], good + b"\x00", good[:9] + b"\x05" + good[10:]):
            self.check(request((2, 2), canvas, rect, data))
            self.check(request((2, 2), canvas, rect, data, 0, 2, 1))
        self.check(request((2, 2), canvas, rect, good, blend=2))
        self.check(request((2, 2), canvas, rect, good, dispose=3))


if __name__ == "__main__":
    unittest.main()
