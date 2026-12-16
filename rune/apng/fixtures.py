"""Original APNG fixtures with portable, bit-exact input bytes."""

import json
from hashlib import sha256
from pathlib import Path
from struct import pack
from typing import NamedTuple
from zlib import adler32, crc32

from rune.animated.capture import REVISION

REFERENCE = Path(__file__).with_name("reference.json")
SIGNATURE = b"\x89PNG\r\n\x1a\n"
RED = bytes.fromhex("f52238ff")
BLUE = bytes.fromhex("2558efff")
GREEN = bytes.fromhex("00db8fff")
HIDDEN = bytes.fromhex("badcfe00")
BACKGROUND = 1
PREVIOUS = 2
OVER = 1

# zlib-compressed scanlines from test_compressed_rows, frozen across zlib versions.
FIXED = bytes.fromhex("789c636060646266616583538c687c2626343e33000dab008b")
DYNAMIC = bytes.fromhex(
    "789cc5d3b101000008c23040f4ff933da353c74c959ce91e16c37e"
    "02fb33b0dfc2fe0af6cfb0afd01b3e3d030c09"
)


def chunk(kind, body=b""):
    return pack(">I", len(body)) + kind + body + pack(">I", crc32(kind + body))


def header(w, h, frames):
    return (
        SIGNATURE
        + chunk(b"IHDR", pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
        + chunk(b"acTL", pack(">II", frames, 0))
    )


def stored(data):
    n = len(data)
    return (
        b"\x78\x01\x01" + pack("<HH", n, 65535 - n) + data + pack(">I", adler32(data))
    )


def raster(width, rgba):
    step = width * 4
    if not rgba or len(rgba) % step:
        raise ValueError("expected whole RGBA rows")
    return stored(
        b"".join(b"\0" + rgba[i : i + step] for i in range(0, len(rgba), step))
    )


class Frame(NamedTuple):
    w: int
    h: int
    stream: bytes
    x: int = 0
    y: int = 0
    dispose: int = 0
    blend: int = 0
    delay: tuple = (1, 10)
    split: int = 65536

    def control(self, seq):
        return chunk(
            b"fcTL",
            pack(
                ">5I2H2B",
                seq,
                self.w,
                self.h,
                self.x,
                self.y,
                *self.delay,
                self.dispose,
                self.blend,
            ),
        )


def animation(w, h, *frames, poster=None):
    parts = [header(w, h, len(frames))]
    if poster is not None:
        parts.append(chunk(b"IDAT", poster))
    seq = 0
    for i, frame in enumerate(frames):
        parts.append(frame.control(seq))
        seq += 1
        for j in range(0, len(frame.stream), frame.split):
            data = frame.stream[j : j + frame.split]
            if i == 0 and poster is None:
                parts.append(chunk(b"IDAT", data))
            else:
                parts.append(chunk(b"fdAT", pack(">I", seq) + data))
                seq += 1
    return b"".join(parts) + chunk(b"IEND")


def late_checksums():
    """An ancillary chunk after IDAT, then corruptions with the original CRC."""
    image = dict(containers())["single"]
    data = chunk(b"raNd", bytes(range(256)) * 16 + b"xyz")
    yield image
    yield image[:-12] + data + image[-12:]
    # Offsets from the start of the checksummed bytes, including the kind.
    for offset in (4, 63, 64, 127, 128, 4095, 4100, 4102):
        broken = bytearray(data)
        broken[4 + offset] ^= 1
        yield image[:-12] + broken + image[-12:]


def containers():
    yield "single", animation(1, 1, Frame(1, 1, raster(1, HIDDEN), delay=(0, 0)))
    yield (
        "filters",
        animation(
            32,
            8,
            Frame(32, 8, DYNAMIC, split=7, delay=(1, 0)),
            Frame(4, 3, FIXED, x=28, y=5, split=1, delay=(1, 60)),
        ),
    )
    alphas = (0, 1, 64, 127, 128, 254, 255)
    base = b"".join(bytes((7, 43, 251, a)) * 7 for a in alphas)
    over = b"".join(bytes((230, 192, 18, a)) for a in alphas) * 7
    yield (
        "alpha",
        animation(
            7,
            7,
            Frame(7, 7, raster(7, base)),
            Frame(7, 7, raster(7, over), blend=OVER),
            Frame(7, 7, raster(7, over)),
        ),
    )
    yield (
        "disposal",
        animation(
            4,
            3,
            Frame(4, 3, raster(4, RED * 12)),
            Frame(2, 2, raster(2, GREEN * 4), x=1, y=1, dispose=PREVIOUS),
            Frame(3, 1, raster(3, BLUE * 3), y=1, dispose=PREVIOUS),
            Frame(2, 2, raster(2, GREEN * 4), x=2, dispose=BACKGROUND),
            Frame(2, 1, raster(2, HIDDEN + BLUE), x=1, y=1, blend=OVER),
        ),
    )
    yield (
        "poster",
        animation(
            3,
            2,
            Frame(1, 1, raster(1, GREEN), x=2, y=1, split=3, delay=(37, 1000)),
            Frame(2, 1, raster(2, BLUE + HIDDEN), blend=OVER, delay=(2, 0)),
            poster=raster(3, RED * 6),
        ),
    )

    from rune.apng import colors

    yield from colors.containers()


def overlap():
    """PREVIOUS overlaps an earlier BACKGROUND. The pinned decoder restores green."""
    return "overlap", animation(
        2,
        1,
        Frame(2, 1, raster(2, RED * 2)),
        Frame(1, 1, raster(1, GREEN), dispose=BACKGROUND),
        Frame(1, 1, raster(1, BLUE), dispose=PREVIOUS),
        Frame(1, 1, raster(1, GREEN), x=1),
    )


def invalid():
    """Each request fails at or before the first displayed frame."""
    first = Frame(1, 1, raster(1, RED))
    head = header(1, 1, 1)
    body = first.control(0) + chunk(b"IDAT", first.stream) + chunk(b"IEND")
    yield "signature", b"?" + head[1:] + body
    yield "zero-width", header(0, 1, 1) + body
    yield "critical", head + chunk(b"ABCD") + body
    yield "sequence", head + first.control(1) + body[len(first.control(0)) :]
    yield "offset", animation(1, 1, first._replace(x=1))
    yield "disposal", animation(1, 1, first._replace(dispose=3))
    yield "blend", animation(1, 1, first._replace(blend=2))
    yield "filter", animation(1, 1, first._replace(stream=stored(b"\x05" + RED)))
    yield "short-row", animation(1, 1, first._replace(stream=stored(b"\0\0")))
    yield "zlib", animation(1, 1, first._replace(stream=b"??" + first.stream[2:]))
    yield "truncated", head + first.control(0) + chunk(b"IDAT", first.stream)[:11]
    yield "crc", head[:32] + bytes([head[32] ^ 1]) + head[33:] + body


def checked(item, reference):
    name, data = item
    if reference["name"] != name or reference["sha256"] != sha256(data).hexdigest():
        raise ValueError(f"changed APNG source for {name}")
    times = tuple(frame["inside"] for frame in reference["frames"])
    hashes = tuple(frame["rgba_sha256"] for frame in reference["frames"])
    return name, data, reference["width"], reference["height"], times, hashes


def report():
    result = json.loads(REFERENCE.read_bytes())
    if (result["rune"], result["image"], result["png"]) != (
        REVISION,
        "0.25.10",
        "0.18.1",
    ):
        raise ValueError("unexpected APNG reference versions")
    return result


def examples():
    for item, reference in zip(containers(), report()["images"], strict=True):
        yield checked(item, reference)


def difference():
    """Return the separate pinned decoder result for the disposal discrepancy."""
    return checked(overlap(), report()["overlap"])
