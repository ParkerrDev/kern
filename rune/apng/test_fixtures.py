"""Check pinned decoder results against small, independently drawn canvases."""

import unittest
from hashlib import sha256
from zlib import decompress

from rune.apng import colors, fixtures
from rune.apng.fixtures import BLUE, GREEN, HIDDEN, RED

CLEAR = bytes(4)


def digest(data):
    return sha256(data).hexdigest()


class References(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frames = {name: hashes for name, _, _, _, _, hashes in fixtures.examples()}

    def test_interlaced_layouts(self):
        paired = 0
        for name, hashes in self.frames.items():
            plain = colors.plain_name(name)
            if name == plain:
                continue
            # Full frames agree. Each following narrower frame exposes
            # the pinned decoder's padded rows in the composite.
            self.assertEqual(hashes[0], self.frames[plain][0])
            self.assertNotEqual(hashes[1], self.frames[plain][1])
            self.assertNotEqual(hashes[2], self.frames[plain][2])
            paired += 1
        self.assertEqual(paired, 20)

    def test_packed_first_frame(self):
        # Compute each first image directly, with no filters, pass map
        # or PNG encoder. Ignore unused bits of partial final bytes.
        for depth in (1, 2, 4, 8):
            levels = 1 << depth
            values = [(11*x + 29*y) % levels for y in range(15) for x in range(17)]
            for transparent in (0, 1):
                gray = bytearray()
                palette = bytearray()
                for value in values:
                    gray.extend([255*value//(levels-1)]*3)
                    gray.append(0 if transparent and value == 1 else 255)
                    palette.extend((i*79+19) % 256 for i in range(3*value, 3*value+3))
                    alpha = value*43 % 256 if transparent and value < levels-1 else 255
                    palette.append(alpha)
                for color, rgba in ((0, gray), (3, palette)):
                    name = f"color-{color}-{depth}-1-{transparent}"
                    self.assertEqual(self.frames[name][0], digest(rgba), name)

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
