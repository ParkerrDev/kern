"""Check straight-alpha conversion against the Paint output and sRGB equations."""

import subprocess
import unittest
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from rune.harness import TARGETS
from rune.paint import image_cases, srgb
from rune.paint.build import build, renderer
from rune.paint.scene import pack
from rune.paint.scenes import ZERO, _paint, _scene
from rune.playback import canvas


def scene(width, height, nearest):
    box = (0, 0, width, height)
    image = _paint(
        7, box, params=(0, 4 if nearest else 0, 0), fill=(0, 0, 0, 1),
        clip=box, border=ZERO,
    )
    return _scene(image, size=(width, height))


@lru_cache(maxsize=65536)
def straight(channel, alpha):
    if not alpha:
        return 0
    value = srgb.f(srgb.decode(channel) / srgb.f(alpha / 255))
    return srgb.encode(min(value, 1))


def convert(raw):
    result = bytearray(raw)
    for i in range(0, len(raw), 4):
        alpha = raw[i + 3]
        for k in range(i, i + 3):
            result[k] = straight(raw[k], alpha)
    return bytes(result)


def ramp():
    # Every pair (sRGB channel, alpha), including out-of-gamut intermediates.
    rgba = bytes(
        byte for a in range(256) for c in range(256)
        for byte in (c, 255 - c, c ^ a, a)
    )
    data = scene(256, 256, True)
    data["images"] = dict(width=256, height=256, data=rgba)
    data["primitives"][0].update(uv=(0, 0, 256, 256), params=(0, 7, 5, 0))
    return pack(data, compact=True)


class Canvas(unittest.TestCase):
    def test_channels(self):
        request = ramp()
        with TemporaryDirectory() as folder:
            renderer_path = Path(folder) / "paint"
            build(renderer(compact=True)[0], "x86_64", renderer_path)
            raw = subprocess.check_output([renderer_path], input=request, timeout=20)
            expected = convert(raw)
            self.assertEqual(len(expected), 4 * 65536)
            for a in range(256):
                for c in range(256):
                    linear = image_cases._linear(c / 255)
                    value = min(1, linear * 255 / a) if a else 0
                    ideal = int(255 * image_cases._srgb(value) + 0.5)
                    pos = 4 * (256 * a + c)
                    self.assertLessEqual(abs(expected[pos] - ideal), 1)
                    self.assertEqual(expected[pos + 3], a)
            for arch, prefix in TARGETS:
                with self.subTest(arch=arch):
                    path = Path(folder) / arch
                    canvas.compile_task(path, arch)
                    cmd = [*prefix, path]
                    self.assertEqual(
                        subprocess.check_output(cmd, input=request, timeout=30),
                        b"KAC1" + expected,
                    )
                    for bad in (request[:-1], request + b"x"):
                        run = subprocess.run(cmd, input=bad, capture_output=True, timeout=10)
                        self.assertEqual((run.returncode, run.stdout, run.stderr), (64, b"", b""))


if __name__ == "__main__":
    unittest.main()
