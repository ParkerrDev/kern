"""Explicit recovery has a stronger gate than an ordinary KTB1 read."""
import json
import random
import unittest
from binascii import crc32
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from struct import pack, unpack
from tempfile import TemporaryDirectory
from unittest.mock import patch

from forms import recovery, storage, table
from tests.forms_persistence import EXAMPLE, command

SALES = "id region qty\n1 north 3\n2 ^ 7\n3 south 8"
ORIGINAL = storage.encode(table.parse(SALES))
DIGEST = sha256(ORIGINAL).hexdigest()


def flip(blob, bit):
    changed = bytearray(blob)
    changed[bit // 8] ^= 1 << (bit % 8)
    return bytes(changed)


class Recovery(unittest.TestCase):
    def test_locations_and_boundaries(self):
        rng = random.Random(51245)
        for size in (0, 1, 493, 494, 495, 510, 512, 513, 8192, 1 << 20):
            blob = storage.encode(table.Table(("word",), (("x" * size,),)))
            digest = sha256(blob).hexdigest()
            n = len(blob) * 8
            for distance in (0, 1, 30, 31, 32, 33, 4095, 4096, 4097, n-1, rng.randrange(n)):
                if distance >= n:
                    continue
                bit = n - 1 - distance
                damaged = flip(blob, bit)
                with self.subTest(size=size, bit=bit):
                    self.assertEqual(recovery.recover(damaged, digest), (blob, bit))
                    with self.assertRaisesRegex(ValueError, "checksum"):
                        storage.decode(damaged)
        self.assertEqual(recovery.recover(ORIGINAL, DIGEST.upper()), (ORIGINAL, None))

    def test_bytes_and_binary64_faults(self):
        # Keep the wire fixture independent of the encoder. Float equality
        # cannot distinguish the sign of zero or compare a NaN payload.
        raw = bytes.fromhex("4b54423102040162860d0400ff00010172870b"
                            "00000000000000802a0000000000f87f000000000000f07f3664e97e")
        nan = bytes.fromhex("2a0000000000f87f")
        rows = ((b"\0\xff", -0.), (None, unpack("<d", nan)[0]),
                (b"", None), (b"\0\xff", float("inf")))
        self.assertEqual(storage.encode(table.Table(("b", "r"), rows)), raw)
        digest = sha256(raw).hexdigest()
        bits = range(len(raw) * 8)
        for i in bits:
            damaged = flip(raw, i)
            with self.assertRaisesRegex(ValueError, "checksum"):
                storage.decode(damaged)
            repaired, position = recovery.recover(damaged, digest)
            self.assertEqual((repaired, position), (raw, i))
            got = storage.decode(repaired).rows
            for (blob, value), (expected, real) in zip(got, rows, strict=True):
                self.assertEqual(blob, expected)
                if real is None:
                    self.assertIsNone(value)
                else:
                    self.assertEqual(pack("<d", value), pack("<d", real))
        for i, j in combinations(bits, 2):
            damaged = flip(flip(raw, i), j)
            with self.assertRaises(ValueError):
                recovery.recover(damaged, digest)

    def test_full_search_limit(self):
        self.assertEqual(recovery.MAX_FILE, 11276428)  # Bound in TableRecovery.lean
        self.assertGreater(storage.MAX_FILE, recovery.MAX_FILE)
        n = recovery.MAX_FILE * 8
        body = bytes(recovery.MAX_FILE - 4)
        syndrome = crc32(body) ^ crc32(b"\1" + body[1:])
        self.assertEqual(recovery._locate(syndrome, n), 0)
        with self.assertRaises(ValueError):
            recovery._locate(syndrome, n-1)

    def test_larger_files_verify_without_repair(self):
        data = storage.encode(table.Table(("x",), (("a" * recovery.MAX_FILE,),)))
        self.assertGreater(len(data), recovery.MAX_FILE)
        digest = sha256(data).hexdigest()
        self.assertEqual(recovery.recover(data, digest), (data, None))
        with self.assertRaisesRegex(ValueError, "single-bit repair covers"):
            recovery.recover(flip(data, 8 * 20), digest)

    def test_fail_closed(self):
        for digest in (None, b"", "", "0" * 63, "0" * 65, "x" * 64, DIGEST + "\n", "0" * 64):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                recovery.recover(ORIGINAL, digest)
        for bad in (None, b"", ORIGINAL[:12], ORIGINAL[:-1], ORIGINAL + b"x",
                    bytearray(ORIGINAL), bytes(storage.MAX_FILE + 1), bytes(recovery.MAX_FILE + 1),
                    flip(flip(ORIGINAL, 0), 1), flip(flip(ORIGINAL, 7), 8)):
            with self.assertRaises(ValueError):
                recovery.recover(bad, DIGEST)
        # A plausible correction leads to a different, perfectly valid table.
        other = storage.encode(table.parse(SALES.replace("south 8", "south 9")))
        wrong = flip(other, 0)
        self.assertEqual(recovery.recover(wrong, sha256(other).hexdigest()), (other, 0))
        for blob in (other, wrong):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                recovery.recover(blob, DIGEST)

    def test_checksum_and_digest_do_not_replace_wire_validation(self):
        body = b"KTB1\1\0\1x\xff"
        malformed = body + crc32(body).to_bytes(4, "little")
        for data in (malformed, flip(malformed, 17)):
            with self.assertRaisesRegex(ValueError, "column"):
                recovery.recover(data, sha256(malformed).hexdigest())

    def test_recover_then_query(self):
        with TemporaryDirectory() as tmp:
            source, target = Path(tmp) / "sales", Path(tmp) / "copy"
            self.assertEqual(command("export", EXAMPLE, "sales", "ktb"), ORIGINAL)
            for bit in (None, 0, 135, len(ORIGINAL)*8-1):
                damaged = ORIGINAL if bit is None else flip(ORIGINAL, bit)
                source.write_bytes(damaged)
                status = command("recover", source, "--sha256", DIGEST, "-o", target)
                self.assertEqual(json.loads(status), {"output": str(target), "corrected_bit": bit})
                self.assertEqual(source.read_bytes(), damaged)
                self.assertEqual(target.read_bytes(), ORIGINAL)
                self.assertEqual(command("query", target, "data ?region=north sum(qty)",
                                         "--format", "json"), b'[{"sum_qty":10}]')
                target.unlink()

    def test_preserve_files_on_failure(self):
        with TemporaryDirectory() as tmp:
            source, target = Path(tmp) / "sales", Path(tmp) / "copy"
            damaged = flip(ORIGINAL, 3)
            source.write_bytes(damaged)
            command("recover", source, "--sha256", "0"*64, "-o", target, ok=False)
            command("recover", source, "--sha256", DIGEST, "-o", source, ok=False)
            with (patch("forms.recovery.os.fsync", side_effect=OSError("I/O")),
                  self.assertRaises(OSError)):
                recovery.recover_to(damaged, DIGEST, target)
            self.assertEqual(list(Path(tmp).iterdir()), [source])
            target.write_bytes(b"keep")
            command("recover", source, "--sha256", DIGEST, "-o", target, ok=False)
            self.assertEqual(target.read_bytes(), b"keep")
            target.unlink()
            target.symlink_to(Path(tmp) / "absent")
            command("recover", source, "--sha256", DIGEST, "-o", target, ok=False)
            self.assertTrue(target.is_symlink())
            self.assertEqual(source.read_bytes(), damaged)
            self.assertEqual(set(Path(tmp).iterdir()), {source, target})
