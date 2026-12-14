"""Check pinned decoder results against small, independently drawn canvases."""

import unittest
from hashlib import sha256
from zlib import decompress

from rune.apng import fixtures
from rune.apng.fixtures import BLUE, GREEN, HIDDEN, RED

CLEAR = bytes(4)


def digest(data):
    return sha256(data).hexdigest()


class References(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frames = {name: hashes for name, _, _, _, _, hashes in fixtures.examples()}

    def test_compressed_rows(self):
        for stream, kind, w, h in (
            (fixtures.FIXED, 1, 4, 3),
            (fixtures.DYNAMIC, 2, 32, 8),
        ):
            expected = b"".join(
                bytes([y % 5]) + bytes((x + y) % 7 for x in range(w * 4))
                for y in range(h)
            )
            self.assertEqual((stream[2] >> 1) & 3, kind)
            self.assertEqual(decompress(stream), expected)

    def test_source_and_poster(self):
        self.assertEqual(self.frames["single"], (digest(HIDDEN),))
        self.assertEqual(
            self.frames["poster"],
            (digest(CLEAR * 5 + GREEN), digest(BLUE + CLEAR * 4 + GREEN)),
        )

    def test_consecutive_restore_and_rectangular_clear(self):
        r, b, g, c = RED, BLUE, GREEN, CLEAR
        expected = (
            r * 12,
            r * 4 + (r + g + g + r) * 2,
            r * 4 + b * 3 + r * 5,
            (r + r + g + g) * 2 + r * 4,
            r + r + c + c + r + r + b + c + r * 4,
        )
        self.assertEqual(self.frames["disposal"], tuple(map(digest, expected)))

    def test_clear_before_previous(self):
        *_, hashes = fixtures.difference()
        self.assertEqual(
            hashes, tuple(map(digest, (RED * 2, GREEN + RED, BLUE + RED, GREEN * 2)))
        )

    def test_invalid_inputs_match_captured_rejections(self):
        rejected = {name: digest(data) for name, data in fixtures.invalid()}
        self.assertEqual(rejected, fixtures.report()["rejected"])


if __name__ == "__main__":
    unittest.main()
