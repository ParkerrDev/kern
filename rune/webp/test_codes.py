"""Check VP8L prefix coding with canonical codes constructed independently."""

import struct
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from rune.harness import TARGETS
from rune.paint.build import build

HERE = Path(__file__).resolve().parent
ORDER = (17, 18, 0, 1, 2, 3, 4, 5, 16, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15)
PROBE = """
  proc main() {
    var pos = 0;
    while pos < len(header) {
      let got = read(0, header, pos, len(header) - pos);
      if got == 0 { return 64; }
      pos = pos + got;
    }
    let n = load32(header, 0);
    if n > len(data) { return 64; }
    pos = len(data) - n;
    while pos < len(data) {
      let got = read(0, data, pos, len(data) - pos);
      if got == 0 { return 64; }
      pos = pos + got;
    }
    bitpos = 8 * (len(data) - n) + load32(header, 4);
    bitend = bitpos + load32(header, 8);
    let count = load32(header, 12);
    if count > len(answer) / 4 { return 64; }
    var i = 0;
    while i < count {
      let tree = load32(header, 16 + i * 8);
      let alphabet = load32(header, 20 + i * 8);
      if tree == 65535 {
        let value = take(alphabet);
        if value < 0 { return 64; }
        store32(answer, 4 * i, value);
      } else {
        if alphabet != 0 && read_codes(tree, alphabet) != 0 { return 64; }
        let value = symbol(tree);
        if value < 0 { return 64; }
        store32(answer, 4 * i, value);
      }
      i = i + 1;
    }
    if bitpos != bitend { return 64; }
    write(1, answer, 0, 4 * count);
    return 0;
  }
}
"""


def source():
    return "\n".join(
        (
            "task { buf header[144]; buf data[8192]; buf answer[64];",
            (HERE / "codes_storage.kn").read_text(),
            (HERE / "codes.kn").read_text(),
            PROBE,
        )
    )


def field(value, width):
    assert 0 <= value < (1 << width)
    return f"{value:0{width}b}"[::-1] if width else ""


def canonical(lengths):
    leaves = sorted((width, value) for value, width in lengths.items() if width)
    if len(leaves) == 1:
        return {leaves[0][1]: ""}
    code = 0
    size = 0
    result = {}
    for width, value in leaves:
        code <<= width - size
        result[value] = f"{code:0{width}b}"
        size = width
        code += 1
    assert code == (1 << size)
    return result


def simple(first, second=None):
    wide = first > 1
    return (
        "1"
        + str(int(second is not None))
        + str(int(wide))
        + field(first, 8 if wide else 1)
        + (field(second, 8) if second is not None else "")
    )


def metadata(widths):
    n = max(4, 1 + max(ORDER.index(v) for v in widths))
    return (
        "0" + field(n - 4, 4) + "".join(field(widths.get(v, 0), 3) for v in ORDER[:n])
    )


def normal(widths, tokens, *, limit=None):
    result = metadata(widths)
    if limit is None:
        result += "0"
    else:
        n = max(1, ((limit - 2).bit_length() + 1) // 2)
        result += "1" + field(n - 1, 3) + field(limit - 2, 2 * n)
    codes = canonical(widths)
    for token in tokens:
        if isinstance(token, tuple):
            symbol, run = token
            base, bits = {16: (3, 2), 17: (3, 3), 18: (11, 7)}[symbol]
            result += codes[symbol] + field(run - base, bits)
        else:
            result += codes[token]
    return result


class Codes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.programs = {}
        for arch, prefix in TARGETS:
            exe = Path(directory.name) / arch
            build(source(), arch, exe)
            cls.programs[arch] = (*prefix, exe)

    def check(self, bits, commands, expected=None, offset=0):
        wire = "1" * offset + bits
        data = int(wire[::-1] or "0", 2).to_bytes((len(wire) + 7) // 8, "little")
        packet = struct.pack("<4I", len(data), offset, len(bits), len(commands))
        packet += b"".join(struct.pack("<II", *c) for c in commands)
        expect = b"".join(struct.pack("<I", value) for value in expected or ())
        for arch, cmd in self.programs.items():
            with self.subTest(
                arch=arch, bits=bits[:60], length=len(bits), offset=offset
            ):
                result = subprocess.run(
                    cmd,
                    check=False,
                    input=packet.ljust(144, b"\0") + data,
                    capture_output=True,
                    timeout=10,
                )
                self.assertEqual(result.stderr, b"")
                self.assertEqual(result.returncode, 64 if expected is None else 0)
                self.assertEqual(result.stdout, expect)

    def test_unaligned_reads(self):
        for offset in range(8):
            for n in (0, 1, 16, 24, 31, 32):
                value = 0xDBC7AF45 & ((1 << n) - 1)
                self.check(field(value, n), [(65535, n)], [value], offset)
        self.check("0" * 32, [(65535, 33)])
        self.check("1" * 30, [(65535, 31)], offset=3)

    def test_simple_code_and_tree_reuse(self):
        self.check(simple(39), [(0, 40), (0, 0)], [39, 39])
        self.check(
            simple(255, 0) + "01" + simple(0, 1) + "0" + "1",
            [(1279, 256), (1279, 0), (0, 256), (1279, 0)],
            [255, 0, 0, 0],
        )
        self.check(simple(7, 7) + "10", [(25, 256), (25, 0)], [7, 7])
        self.check(
            simple(0) + simple(1, 3) + "1" + simple(255),
            [(16, 40), (16, 40), (16, 256)],
            [0, 3, 255],
        )
        for bits in (
            simple(40),
            simple(1, 40) + "1",
            simple(255, 0) + "0",
            simple(1, 2),
        ):
            self.check(bits, [(0, 40)])
        self.check(simple(0), [(1280, 40)])
        self.check(simple(0), [(0, 2329)])

    def test_canonical_depth_and_isolation(self):
        lengths = [*range(1, 16), 15]
        bits = normal(dict.fromkeys(range(16), 4), lengths, limit=16)
        codes = canonical(dict(enumerate(lengths)))
        seq = [15, 3, 14, 0, 9, 11, 2]
        commands = [(1234, 256), (1278, 40)] + [(1234, 0)] * (len(seq) - 1)
        stream = bits + codes[15] + simple(12) + "".join(codes[v] for v in seq[1:])
        self.check(stream, commands, [15, 12, *seq[1:]], offset=7)
        self.check(bits + codes[15][:-1], [(0, 256)])

    def test_largest_dense_table(self):
        lengths = [11] * 1768 + [12] * 560
        bits = normal({11: 1, 12: 1}, lengths, limit=2328)
        codes = canonical(dict(enumerate(lengths)))
        seq = [2327, 1768, 0, 128, 2046, 1767]
        self.check(
            bits + "".join(codes[v] for v in seq),
            [(1279, 2328)] + [(1279, 0)] * (len(seq) - 1),
            seq,
            offset=5,
        )

    def test_repeated_lengths(self):
        # Repeat 16 uses the last nonzero width, including across a run of zeros.
        stream = normal({2: 1, 16: 2, 17: 2}, [2, (17, 10), (16, 3)], limit=3)
        self.check(stream + "11000110", [(1279, 40)] + [(1279, 0)] * 3, [13, 0, 11, 12])
        stream = normal({0: 1, 2: 2, 16: 2}, [2, 0, (16, 3)], limit=3)
        self.check(stream + "1101", [(4, 40), (4, 0)], [4, 2])
        # Before any nonzero width, a run of 16's produces 8-bit codes.
        stream = normal({16: 1}, [(16, 6)] * 42 + [(16, 4)], limit=43)
        self.check(stream + "1111011110000000", [(0, 256), (0, 0)], [247, 128])
        # The last assignable leaf is a color cache index, beyond the byte range.
        stream = normal({1: 1, 18: 1}, [(18, 138)] * 16 + [(18, 119), 1])
        self.check(stream, [(1279, 2328), (1279, 0)], [2327, 2327])
        self.check(normal({1: 1}, [1, 1], limit=2) + "1", [(0, 256)], [1])

    def test_invalid_trees(self):
        for stream in (
            metadata({0: 0}),
            metadata({1: 2, 2: 2}),
            metadata({1: 1, 2: 1, 3: 1}),
            normal({0: 1}, [0] * 40),
            normal({2: 1}, [2, 2], limit=2),
            normal({1: 1}, [1, 1, 1], limit=3),
            normal({2: 1, 0: 1}, [2, 0], limit=2),
            normal({18: 1}, [(18, 41)]),
            normal({1: 1}, [1, 1], limit=41),
        ):
            self.check(stream, [(0, 40)])

    def test_truncated_headers(self):
        for stream in (
            simple(231, 11) + "1",
            normal({1: 1, 18: 1}, [(18, 38), 1, 1], limit=3) + "1",
        ):
            for n in range(len(stream)):
                self.check(stream[:n], [(0, 256)])


if __name__ == "__main__":
    unittest.main()
