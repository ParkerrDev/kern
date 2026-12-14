"""Check the pinned decoder results directly against the source RGBA patterns."""

import unittest
from hashlib import sha256

from rune.webp import fixtures as f


def over(src, dst):
    if src[3] == 0:
        return dst
    weight = (dst[3] * (255 - src[3]) + 127) // 255
    alpha = src[3] + weight
    scale = (1 << 24) // alpha
    rgb = bytes(
        ((s * src[3] + d * weight) * scale) >> 24
        for s, d in zip(src[:3], dst[:3], strict=True)
    )
    return rgb + bytes([alpha])


def canvases(w, h, frames):
    has_alpha = any(min(frame.rgba[3::4]) < 255 for frame in frames)
    canvas = [f.CLEAR] * (w * h)
    clear = set()
    for frame in frames:
        # The pinned decoder clears the entire canvas on a full redraw after disposal.
        if clear and (frame.w, frame.h) == (w, h):
            canvas = [f.CLEAR] * (w * h)
        for i in clear:
            canvas[i] = f.CLEAR
        clear = set()
        for j in range(frame.w * frame.h):
            y, x = divmod(j, frame.w)
            i = (frame.y + y) * w + frame.x + x
            color = frame.rgba[4 * j : 4 * j + 4]
            canvas[i] = over(color, canvas[i]) if frame.blend else color
            if frame.dispose:
                clear.add(i)
        rgba = bytearray(b"".join(canvas))
        if not has_alpha:
            rgba[3::4] = b"\xff" * (w * h)
        yield sha256(rgba).hexdigest()


class References(unittest.TestCase):
    def test_source_pixels_and_delays(self):
        for (name, w, h, frames), example, ref in zip(
            f.animations(), f.examples(), f.report()["images"], strict=True
        ):
            with self.subTest(name=name):
                source_name, _, width, height, times, digests = example
                self.assertEqual((source_name, width, height), (name, w, h))
                self.assertEqual(tuple(canvases(w, h, frames)), digests)
                start = 0.0
                for frame, inside, end in zip(frames, times, ref["ends"], strict=True):
                    expected = (
                        start + (100 if frame.delay <= 10 else frame.delay) / 1000
                    )
                    self.assertEqual(end, expected)
                    self.assertLess(start, inside)
                    self.assertLess(inside, end)
                    start = end

    def test_lossless_frames(self):
        for name, data, _, _, times, _ in f.examples():
            with self.subTest(name=name):
                pos = 44
                palette = []
                for _ in times:
                    self.assertEqual(data[pos : pos + 4], b"ANMF")
                    self.assertEqual(data[pos + 24 : pos + 28], b"VP8L")
                    flags = int.from_bytes(data[pos + 37 : pos + 39], "little")
                    if flags & 7 == 7:
                        palette.append(1 + ((flags >> 3) & 255))
                    pos += 8 + int.from_bytes(data[pos + 4 : pos + 8], "little")
                self.assertEqual(pos, len(data))
                if name == "palette":
                    self.assertEqual(palette, [2, 4, 10, 17, 127])

    def test_invalid_sources(self):
        rejected = {name: sha256(data).hexdigest() for name, data in f.invalid()}
        self.assertEqual(rejected, f.report()["rejected"])


if __name__ == "__main__":
    unittest.main()
