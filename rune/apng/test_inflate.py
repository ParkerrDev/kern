"""Compare Kern scanline inflation with zlib and exercise DEFLATE boundaries."""

import random
import struct
import subprocess
import unittest
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory

from rune.harness import TARGETS
from rune.paint.build import build

HERE = Path(__file__).resolve().parent
MAX_RAW = 2048 * (1 + 4 * 2048)
MAX_Z = 1 << 24


def source():
    return f"""task {{
  buf header[8];
  buf compressed[{MAX_Z}];
  buf inflated[{MAX_RAW}];
{(HERE / "inflate_storage.kn").read_text()}
{(HERE / "inflate.kn").read_text()}
  proc main() {{
    var pos = 0;
    while pos < len(header) {{
      let got = read(0, header, pos, len(header) - pos);
      if got == 0 {{ return 64; }}
      pos = pos + got;
    }}
    let n = load32(header, 0);
    let expected = load32(header, 4);
    if n > len(compressed) {{ return 64; }}
    pos = 0;
    while pos < n {{
      let got = read(0, compressed, pos, n - pos);
      if got == 0 {{ return 64; }}
      pos = pos + got;
    }}
    if inflate(n, expected) != 0 {{ return 64; }}
    write(1, inflated, 0, expected);
    return 0;
  }}
}}
"""


def wrap(payload, expected=b"", header=b"\x78\x01"):
    return header + payload + struct.pack(">I", zlib.adler32(expected))


def bits(*fields):
    # Fields are in transmission order, including canonical Huffman codes.
    stream = "".join(fields)
    return int(stream[::-1], 2).to_bytes((len(stream) + 7) // 8, "little")


def compressed(data, strategy=zlib.Z_DEFAULT_STRATEGY, level=6):
    encoder = zlib.compressobj(level, strategy=strategy)
    return encoder.compress(data) + encoder.flush()


class Inflate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.programs = {}
        for arch, prefix in TARGETS:
            exe = Path(directory.name) / arch
            build(source(), arch, exe)
            cls.programs[arch] = (*prefix, exe)

    def check(self, packet, size, expected=None):
        for arch, cmd in self.programs.items():
            with self.subTest(arch=arch, size=size, prefix=packet[:20].hex()):
                result = subprocess.run(
                    cmd,
                    check=False,
                    input=struct.pack("<II", len(packet), size) + packet,
                    capture_output=True,
                    timeout=12,
                )
                self.assertEqual(result.stderr, b"")
                self.assertEqual(result.returncode, 64 if expected is None else 0)
                self.assertEqual(result.stdout, expected or b"")

    def replay(self, packet, expected):
        self.assertEqual(zlib.decompress(packet), expected)
        self.check(packet, len(expected), expected)

    def test_block_types(self):
        rng = random.Random(233)
        rows = bytes(rng.randrange(12) for _ in range(8192))
        for packet, kind in [
            (compressed(rows, level=0), 0),
            (compressed(rows, zlib.Z_FIXED), 1),
            (compressed(rows), 2),
        ]:
            self.assertEqual(packet[2] >> 1 & 3, kind)
            self.replay(packet, rows)
        for data in [b"", bytes(range(256)), b"x" * 65537, rng.randbytes(74000)]:
            self.replay(compressed(data), data)

    def test_multiblock(self):
        encoder = zlib.compressobj()
        chunks = [b"rgba" * 100, b"rgba" * 200, bytes(range(256)) * 100]
        packet = (
            b"".join(
                encoder.compress(chunk) + encoder.flush(zlib.Z_SYNC_FLUSH)
                for chunk in chunks
            )
            + encoder.flush()
        )
        self.replay(packet, b"".join(chunks))

    def test_maximum_window(self):
        history = bytes(range(256)) * 128
        stored = struct.pack("<BHH", 0, 32768, 32767) + history
        match = bits("110", "0000001", "11101", "1" * 13, "0000000")
        raw = history + history[:3]
        self.replay(wrap(stored + match, raw), raw)
        # Same bytes and checksum with CINFO reduced to a 16 KiB window.
        self.check(wrap(stored + match, raw, b"\x68\x05"), len(raw))

    def test_maximum_length(self):
        # One zero literal followed by a distance-one match.
        def run(code, total):
            payload = bits("110", "00110000", code, "00000", "0000000")
            return wrap(payload, bytes(total))

        self.replay(run("11000100" + "01111", 258), bytes(258))
        self.replay(run("11000101", 259), bytes(259))
        self.check(run("11000100" + "11111", 259), 259)

    def test_singleton_alphabet(self):
        # Code lengths are 0 or 1. Only the end symbol has a code.
        header = "0" * 10 + "0111" + "000" * 3
        lengths = "100" + "000" * 13 + "100"
        singleton = header + lengths + "0" * 256 + "100"
        self.replay(wrap(bits("101", singleton)), b"")
        fixed = "010" + "0000000"
        self.replay(wrap(bits(fixed, "001", singleton, "110", "0000000")), b"")
        # A two-bit singleton leaves an incomplete literal tree. A two-bit
        # code length alphabet for only 0 and 1 also leaves unused codes.
        for invalid in [
            "100" + "000" * 11 + "100000000" + "0" * 256 + "1000",
            "010" + "000" * 13 + "010" + "00" * 256 + "01000",
        ]:
            packet = wrap(bits("101", header, invalid))
            with self.assertRaises(zlib.error):
                zlib.decompress(packet)
            self.check(packet, 0)

    def test_block_budget(self):
        empty = b"\x00\x00\x00\xff\xff"
        final = b"\x03\x00"
        self.replay(wrap(empty * 65535 + final), b"")
        self.check(wrap(empty * 65536 + final), 0)

    def test_integrity(self):
        packet = compressed(b"test")
        for n in range(len(packet)):
            self.check(packet[:n], 4)
        for i in (0, 1, -4, -3, -2, -1):
            broken = bytearray(packet)
            broken[i] ^= 1
            self.check(broken, 4)
        self.check(packet + b"\0", 4)
        self.check(packet[:-4] + b"\0" + packet[-4:], 4)
        self.check(packet, 3)
        self.check(packet, 5)
        self.check(packet, MAX_RAW + 1)
        for cmf in [0x77, 0x88]:
            self.check(bytes([cmf, -(cmf << 8) % 31]) + packet[2:], 4)
        encoder = zlib.compressobj(zdict=b"test")
        self.check(encoder.compress(b"test") + encoder.flush(), 4)

    def test_reject_blocks(self):
        self.check(wrap(b"\x01\x00\x00\xff\x00"), 0)  # Invalid length complement.
        for payload in [
            b"\x07",  # Reserved block type.
            bits("110", "11000110", "0000000"),  # Reserved length code.
            bits("110", "0000001", "11110", "0000000"),  # Reserved distance.
            bits("110", "0000001", "00000", "0000000"),  # No history.
            bits("101", "11111", "00000", "0000"),  # HLIT over 286.
            bits("101", "0" * 14, "100" * 4),  # Oversubscribed lengths.
            bits("101", "0" * 14, "010" * 2, "0" * 6),  # Incomplete lengths.
            bits("101", "0" * 14, "100100000000", "0"),  # Repeat first.
            bits("101", "0" * 14, "000100100000", "11111111" * 2),  # Repeat overrun.
        ]:
            with self.assertRaises(zlib.error):
                zlib.decompress(wrap(payload))
            self.check(wrap(payload), 3)


if __name__ == "__main__":
    unittest.main()
