"""Encode deterministic RGBA patterns with libwebp methods 0 through 6, then compare both CPUs."""

import subprocess
from io import BytesIO
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from PIL import Image, __version__, features

from rune.animated.protocol import frame, pack
from rune.harness import TARGETS
from rune.webp import fixtures as f
from rune.webp.build import compile_task


def patterns():
    rng = Random(603)
    shapes = [
        (1, 1),
        (1, 19),
        (19, 1),
        (5, 7),
        (127, 60),
        (65, 65),
        (128, 128),
        (180, 32),
        (17, 33),
        (4, 257),
    ]
    for i in range(336):
        w, h = rng.choice(shapes)
        kind = i // 7 % 8
        if kind == 0:
            image = f.solid(w, h, f.RED)
        elif kind == 1:
            image = f.solid(w, h, f.HALF)
        elif kind == 2:
            image = f.pixels(w, h, f.gradient)
        elif kind == 3:
            image = f.pixels(w, h, f.tiles)
        elif kind == 4:
            image = f.Frame(w, h, rng.randbytes(4 * w * h))
        elif kind == 5:
            image = f.indexed(w, h, rng.randrange(2, 256))
        elif kind == 6:
            image = f.pixels(w, h, lambda x, y: bytes((x % 7, y % 11, x % 13, 255)))
        else:
            image = f.pixels(
                w, h, lambda x, y: bytes(((x + y) % 256, (x - y) % 256, x, 0))
            )
        yield image._replace(method=i % 7)


def compare(work):
    programs = {}
    for arch, prefix in TARGETS:
        exe = work / arch
        compile_task(exe, arch)
        programs[arch] = [*prefix, exe]
    total = 0
    count = 0
    for image in patterns():
        data = f.chunk(b"RIFF", b"WEBP" + f.encode_frame(image)[24:])
        with Image.open(BytesIO(data)) as decoder:
            rgba = decoder.convert("RGBA").tobytes()
        if rgba != image.rgba:
            raise ValueError(f"libwebp changed source pixels for input {count}")
        for arch, command in programs.items():
            output = subprocess.check_output(
                command, input=pack(data, 1, (0,)), timeout=10
            )
            if frame(output) != (image.w, image.h, 1, 0, None, rgba):
                raise ValueError(f"{arch} differs for input {count}")
        count += 1
        total += image.w * image.h
    print(
        f"Pillow {__version__}, libwebp {features.version('webp')}, {count} stills and {total} pixels per target"
    )


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        compare(Path(tmp))
