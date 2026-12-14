"""Original VP8L animations. Pillow is needed only to reproduce the encoded bytes."""

import argparse
import json
from hashlib import sha256, shake_256
from io import BytesIO
from pathlib import Path
from struct import pack
from typing import NamedTuple

from rune.animated.capture import REVISION

HERE = Path(__file__).resolve().parent
REFERENCE = HERE / "reference.json"
FIXTURES = HERE / "fixtures"
RED = bytes.fromhex("ee2444ff")
GREEN = bytes.fromhex("36e08fff")
BLUE = bytes.fromhex("365bffff")
HIDDEN = bytes.fromhex("a97e5400")
CLEAR = bytes(4)
HALF = bytes.fromhex("3e8fdb80")
ALPHAS = (0, 1, 63, 127, 128, 254, 255)


class Frame(NamedTuple):
    w: int
    h: int
    rgba: bytes
    x: int = 0
    y: int = 0
    delay: int = 50
    blend: bool = False
    dispose: bool = False
    method: int = 6


def solid(w, h, color, **kwargs):
    return Frame(w, h, color * (w * h), **kwargs)


def pixels(w, h, pixel, **kwargs):
    return Frame(
        w, h, b"".join(pixel(x, y) for y in range(h) for x in range(w)), **kwargs
    )


def indexed(w, h, count):
    palette = [shake_256(bytes([i])).digest(4) for i in range(count)]
    return pixels(w, h, lambda x, y: palette[(x + w * y) % count], method=4)


def gradient(x, y):
    return bytes(
        ((3 * x + y) % 256, (x + 5 * y) % 256, (13 * x - y) % 256, (x + y) % 256)
    )


def tiles(x, y):
    if x < 128:
        return gradient(x, y) if y < 64 else (RED, GREEN, BLUE)[(x + y) % 3]
    if y < 64:
        return bytes((x, x, x, 255))
    return shake_256(bytes((x, y))).digest(4)


def animations():
    yield (
        "simple",
        2,
        1,
        (
            solid(2, 1, RED, delay=0),
            solid(2, 1, HIDDEN, delay=10),
            solid(2, 1, BLUE, delay=11),
        ),
    )
    yield (
        "opaque",
        6,
        4,
        (
            solid(2, 2, GREEN, x=4, y=2),
            solid(1, 1, RED),
        ),
    )
    yield (
        "overlap",
        6,
        4,
        (
            solid(6, 4, RED),
            solid(4, 2, GREEN, x=2, y=2, dispose=True),
            solid(2, 1, HALF, x=2, y=2, blend=True),
            solid(1, 1, HIDDEN, x=4, blend=True),
        ),
    )
    yield (
        "full",
        4,
        2,
        (
            solid(4, 2, BLUE),
            solid(2, 2, RED, x=2, dispose=True),
            solid(4, 2, HALF, blend=True),
        ),
    )
    yield (
        "alpha",
        7,
        7,
        (
            pixels(7, 7, lambda x, y: bytes((13, 50, 249, ALPHAS[y]))),
            pixels(7, 7, lambda x, y: bytes((251, 174, 37, ALPHAS[x])), blend=True),
        ),
    )
    yield (
        "palette",
        31,
        17,
        tuple(indexed(31, 17, count) for count in (2, 4, 10, 17, 127)),
    )
    yield (
        "gradient",
        128,
        96,
        (
            pixels(128, 96, gradient),
            pixels(91, 47, lambda x, y: gradient(y, x), x=28, y=44, blend=True),
        ),
    )
    yield (
        "entropy",
        256,
        128,
        (
            pixels(256, 128, tiles, method=4),
            Frame(96, 96, shake_256(b"VP8L fixture").digest(96 * 96 * 4), x=160, y=32),
        ),
    )


def u24(n):
    return n.to_bytes(3, "little")


def chunk(kind, body):
    return kind + pack("<I", len(body)) + body + bytes(len(body) % 2)


def encode_frame(frame):
    from PIL import Image

    raw = BytesIO()
    image = Image.frombytes("RGBA", (frame.w, frame.h), frame.rgba)
    image.save(
        raw, format="WEBP", lossless=True, exact=True, quality=100, method=frame.method
    )
    data = raw.getvalue()[12:]
    if data[:4] != b"VP8L":
        raise ValueError("expected a single lossless image")
    fields = (frame.x // 2, frame.y // 2, frame.w - 1, frame.h - 1, frame.delay)
    flags = frame.dispose + 2 * (not frame.blend)
    return chunk(b"ANMF", b"".join(map(u24, fields)) + bytes([flags]) + data)


def encode(w, h, frames):
    alpha = any(min(frame.rgba[3::4]) < 255 for frame in frames)
    flags = 2 | (16 if alpha else 0)
    header = chunk(b"VP8X", pack("<I", flags) + u24(w - 1) + u24(h - 1))
    # Rune explicitly chooses transparent black over this opaque background hint.
    anim = chunk(b"ANIM", bytes.fromhex("1074ffff0200"))
    return chunk(b"RIFF", b"WEBP" + header + anim + b"".join(map(encode_frame, frames)))


def containers():
    for name, *_ in animations():
        yield name, (FIXTURES / f"{name}.webp").read_bytes()


def invalid():
    sample = (FIXTURES / "simple.webp").read_bytes()
    for name, offset, change in (
        ("signature", 0, b"?"),
        ("outside", 52, u24(1)),
        ("inconsistent", 58, u24(0)),
        ("codec", 68, b"XXXX"),
        ("length", 72, pack("<I", 1000)),
        ("vp8l", 76, b"?"),
        ("version", 80, b"\xe0"),
    ):
        yield name, sample[:offset] + change + sample[offset + len(change) :]


def report():
    result = json.loads(REFERENCE.read_bytes())
    if (result["rune"], result["image"], result["image-webp"]) != (
        REVISION,
        "0.25.10",
        "0.2.4",
    ):
        raise ValueError("unexpected WebP reference versions")
    return result


def examples():
    for (name, data), ref in zip(containers(), report()["images"], strict=True):
        if ref["name"] != name or ref["sha256"] != sha256(data).hexdigest():
            raise ValueError(f"changed WebP source for {name}")
        times = tuple(frame["inside"] for frame in ref["frames"])
        hashes = tuple(frame["rgba_sha256"] for frame in ref["frames"])
        yield name, data, ref["width"], ref["height"], times, hashes


if __name__ == "__main__":
    from PIL import __version__, features

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    if (__version__, features.version("webp")) != ("13.0.0", "1.6.0"):
        raise SystemExit("regenerate with Pillow 13.0.0 and libwebp 1.6.0")
    for name, w, h, frames in animations():
        path = FIXTURES / f"{name}.webp"
        data = encode(w, h, frames)
        if args.check:
            if data != path.read_bytes():
                raise SystemExit(f"WebP encoder output changed for {name}")
        else:
            path.write_bytes(data)
