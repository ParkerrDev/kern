"""Standalone KMAP0001 byte controls. No compiler or candidate artifact execution."""
import argparse
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE_LIMIT = 8 << 20
IMAGE_LIMIT = 16 << 20
ROW_LIMIT = 1 << 20
BINARY = None
FULL = False


def table_entry(value):
    for _ in range(8):
        value = (value >> 1) ^ (0x82F63B78 if value & 1 else 0)
    return value


TABLE = tuple(map(table_entry, range(256)))


def crc(data):
    value = 0xFFFFFFFF
    for byte in data:
        value = (value >> 8) ^ TABLE[(value ^ byte) & 255]
    return value ^ 0xFFFFFFFF


def seal(payload):
    return payload + struct.pack("<I", crc(payload))


def image(magic=b"\x7fELF", machine=62, length=512, fill=0):
    # Dummy bytes in a Kern-shaped envelope. The only invoked file is the locator.
    header = bytearray(176)
    storage = 4096 if magic == b"KTM1" else 64
    struct.pack_into("<4sBBB9xHHIQQQIHHHHHH", header, 0, magic, 2, 1, 1, 3, machine, 1,
                     176, storage, 0, 0, 64, 56, 2, 0, 0, 0)
    struct.pack_into("<IIQQQQQQ", header, 64, 1, 5, 0, 0, 0, length, length, 4096)
    struct.pack_into("<IIQQQQQQ", header, 120, 0x6474E551, 6, 0, 0, 0, 0, 0, 16)
    return seal(bytes(header) + bytes([fill]) * (length-184) + b"KRN1")


def map_seal(payload):
    return payload + struct.pack("<Q", crc(payload))


def mapping(source, artifact, rows):
    trailer = struct.unpack_from("<I", artifact, len(artifact)-4)[0]
    raw = bytearray(48 + 16*len(rows))
    struct.pack_into("<8s5Q", raw, 0, b"KMAP0001", len(source), crc(source), len(artifact), trailer, len(rows))
    for i, (offset, line) in enumerate(rows):
        struct.pack_into("<2Q", raw, 48+16*i, offset, line)
    return map_seal(raw)


class Locator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory(prefix="kern-locate-")
        cls.addClassCleanup(cls.work.cleanup)
        cls.directory = Path(cls.work.name)
        cls.binary = BINARY
        if cls.binary is None:
            cls.binary = cls.directory / "kern-locate"
            obj = cls.directory / "locate.o"
            subprocess.run(["as", "--64", "native/locate/locate.s", "-o", obj], cwd=ROOT, check=True)
            subprocess.run(["ld", "-o", cls.binary, obj], cwd=ROOT, check=True)

    def setUp(self):
        self.src = self.directory / "a b.kn"
        self.out = self.directory / "output"
        self.map = self.directory / "source.map"
        self.source = b"first\nsecond\r\n\nlast\xff"
        self.image = image()
        self.rows = [(176, 2), (191, 4), (205, 1), (231, 3)]
        self.src.write_bytes(self.source)
        self.out.write_bytes(self.image)
        self.map.write_bytes(mapping(self.source, self.image, self.rows))

    def invoke(self, offset, stdout=subprocess.PIPE):
        args = [self.binary, self.src.name, self.map.name, self.out.name, str(offset)]
        return subprocess.run(args, cwd=self.directory, stdout=stdout, stderr=subprocess.PIPE, timeout=10)

    def check(self, offset, line, content):
        result = self.invoke(offset)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")
        self.assertEqual(result.stdout, os.fsencode(self.src.name) + f":{line}\n".encode() + content + b"\n")

    def reject(self, offset=176):
        result = self.invoke(offset)
        self.assertEqual(result.returncode, 2, (offset, result.stdout, result.stderr))
        self.assertEqual(result.stdout, b"")
        self.assertTrue(result.stderr.strip())

    def test_castagnoli_vector_and_resealed_swap(self):
        self.assertEqual(crc(b"123456789"), 0xE3069283)
        other = image(fill=1)
        self.assertEqual(crc(other), 0x48674BC7)
        self.assertEqual(crc(other), crc(self.image))
        self.assertNotEqual(other[-4:], self.image[-4:])
        self.out.write_bytes(other)
        self.reject()

    def test_intervals(self):
        for magic in (b"\x7fELF", b"KTM1"):
            for machine in (62, 183):
                artifact = image(magic, machine)
                self.out.write_bytes(artifact)
                self.map.write_bytes(mapping(self.source, artifact, self.rows))
                self.reject(175)
                self.check(176, 2, b"second\r")
                self.check(190, 2, b"second\r")
                self.check("0xbf", 4, b"last\xff")
                self.check(204, 4, b"last\xff")
                self.check("0XCD", 1, b"first")
                self.check("000230", 1, b"first")
                self.check(231, 3, b"")
                self.check(len(artifact)-5, 3, b"")
                for pos in range(len(artifact)-4, len(artifact)+1):
                    self.reject(pos)

    def test_sentinel(self):
        self.map.write_bytes(mapping(self.source, self.image, self.rows + [(240, 0)]))
        self.check(239, 3, b"")
        self.reject(240)
        self.reject(400)

    def test_invalid_offsets(self):
        for value in ("", "-1", "+176", "0x", "0X", "0xzz", "0xaf?", "xx176", "176 ", " 176",
                      "1_76", "1e2", "0176a", "9" * 10000, str((1 << 64)+176), "0x100000000000000b0"):
            with self.subTest(value=value[:24]):
                self.reject(value)
        for args in ([], [self.src.name, self.map.name, self.out.name, "176", "extra"]):
            result = subprocess.run([self.binary, *args], cwd=self.directory, capture_output=True, timeout=5)
            self.assertEqual((result.returncode, result.stdout), (2, b""))

    def test_corrupt_snapshots(self):
        for path in (self.src, self.map, self.out):
            data = path.read_bytes()
            for pos in (0, len(data)//2, len(data)-1):
                corrupt = bytearray(data)
                corrupt[pos] ^= 1
                path.write_bytes(corrupt)
                self.reject()
            for changed in (b"", data[:3], data[:-1], data + b"\0"):
                path.write_bytes(changed)
                self.reject()
            path.unlink()
            self.reject()
            path.mkdir()
            self.reject()
            path.rmdir()
            os.mkfifo(path)
            self.reject()
            path.unlink()
            path.write_bytes(data)

    def test_map_shape_and_high_bits(self):
        original = self.map.read_bytes()
        for field, value in [(0, 0), (8, 0), (16, crc(self.source) | (1 << 32)),
                             (24, len(self.image)+1), (32, crc(self.image[:-4]) | (1 << 32)),
                             (40, 0), (40, ROW_LIMIT+1), (40, (1 << 60)+len(self.rows))]:
            data = bytearray(original[:-8])
            struct.pack_into("<Q", data, field, value)
            self.map.write_bytes(map_seal(data))
            self.reject()
        for tail in (original[:-8] + b"\0", original[:-9], original[:-8] + bytes(16)):
            self.map.write_bytes(map_seal(tail))
            self.reject()

    def test_every_row_is_checked(self):
        for rows in [[], [(176, 0)], [(176, 1), (200, 0), (230, 1)],
                     [(176, 1), (176, 2)], [(176, 1), (175, 2)], [(176, 1), (508, 3)],
                     [(176, 1), (500, 5)], [(176, 1), (500, 1 << 63)],
                     [(176, 1), (509, 0)], [(176, 1), (1 << 63, 1)]]:
            with self.subTest(rows=rows):
                self.map.write_bytes(mapping(self.source, self.image, rows))
                self.reject()

    def test_corrupt_image_with_matching_map(self):
        for index in (0, 4, 18, 96, 104, len(self.image)-8):
            payload = bytearray(self.image[:-4])
            payload[index] ^= 1
            artifact = seal(payload)
            self.out.write_bytes(artifact)
            self.map.write_bytes(mapping(self.source, artifact, self.rows))
            self.reject()
        damaged = self.image[:200] + b"x" + self.image[201:]
        self.out.write_bytes(damaged)
        self.map.write_bytes(mapping(self.source, damaged, self.rows))
        self.reject()

    def test_source_records(self):
        for payload in (b"ok\0bad", b"ok\n"):
            self.src.write_bytes(payload)
            line = 1 if b"\0" in payload else 2
            self.map.write_bytes(mapping(payload, self.image, [(176, line)]))
            self.reject()
        for payload, answer in ((b"z", b"z"), (b"\n", b""), (b"x\n", b"x")):
            self.src.write_bytes(payload)
            self.map.write_bytes(mapping(payload, self.image, [(176, 1)]))
            self.check(176, 1, answer)

    def test_output_errors(self):
        reader, writer = os.pipe()
        os.close(reader)
        with os.fdopen(writer, "wb") as sink:
            self.assertEqual(self.invoke(176, sink).returncode, 2)
        with open("/dev/full", "wb") as sink:
            self.assertEqual(self.invoke(176, sink).returncode, 2)

    def test_oversized_files(self):
        for path, maximum in ((self.src, SOURCE_LIMIT), (self.map, 56 + 16*ROW_LIMIT), (self.out, IMAGE_LIMIT)):
            original = path.read_bytes()
            with path.open("wb") as stream:
                stream.truncate(maximum+1)
            self.reject()
            path.write_bytes(original)

    def test_exact_caps(self):
        if not FULL:
            self.skipTest("use --full for all three exact size boundaries")
        source = b"\n" * (SOURCE_LIMIT-1) + b"z"
        artifact = image(length=IMAGE_LIMIT)
        self.src.write_bytes(source)
        self.out.write_bytes(artifact)

        class Rows:
            def __len__(self):
                return ROW_LIMIT

            def __iter__(self):
                for i in range(ROW_LIMIT):
                    yield 176+i, (i+1)*(SOURCE_LIMIT//ROW_LIMIT)

        self.map.write_bytes(mapping(source, artifact, Rows()))
        self.check(176+ROW_LIMIT-1, SOURCE_LIMIT, b"z")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", nargs="?", type=Path, help="optional prebuilt kern-locate")
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    BINARY = args.binary.resolve(strict=True) if args.binary else None
    FULL = args.full
    unittest.main(argv=sys.argv[:1], verbosity=2)
