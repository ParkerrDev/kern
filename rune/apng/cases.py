"""Playback probes shared by the desktop runners and local decoder tests."""

import json
from base64 import b64encode
from hashlib import sha256
from struct import pack

from rune.animated import protocol
from rune.apng import colors, fixtures as f
from rune.apng.replay_apng import PROGRAMS


def rejects():
    yield from f.invalid()
    yield from colors.rejects()
    red = f.Frame(1, 1, f.raster(1, f.RED))
    blue = red._replace(stream=f.raster(1, f.BLUE))
    head = f.header(1, 1, 2)
    data = f.chunk(b"IDAT", red.stream)
    first = head + red.control(0) + data
    last = blue.control(1)
    block = f.chunk(b"fdAT", pack(">I", 2) + blue.stream)
    end = f.chunk(b"IEND")
    good = first + last + block + end
    yield "missing-end", good[:-12]
    yield "trailing", good + b"x"
    yield "frame-count", first + end
    yield "empty-frame", first + last + end
    yield "frame-outside", first + blue._replace(y=1).control(1) + block + end
    yield (
        "bad-second-zlib",
        first + last + f.chunk(b"fdAT", pack(">I", 2) + blue.stream[:-1]) + end,
    )
    yield "bad-second-crc", good[:-13] + bytes([good[-13] ^ 1]) + end
    yield "bad-frame-seq", first + blue.control(2) + block + end
    yield (
        "bad-data-seq",
        first + last + f.chunk(b"fdAT", pack(">I", 3) + blue.stream) + end,
    )
    yield (
        "split-idat",
        first + f.chunk(b"tEXt", b"x\0a") + f.chunk(b"IDAT") + last + block + end,
    )
    yield "wrong-data-kind", first + last + data + end
    yield "extra-control", head + red.control(0) + last + data + end
    yield "short-length", head + b"\xff" * 4 + good[len(head) + 4 :]
    yield "duplicate-animation", head + head[33:] + good[len(head) :]
    yield (
        "rgb-extra-byte",
        f.SIGNATURE
        + f.chunk(b"IHDR", pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
        + good[33:],
    )
    yield (
        "interlace",
        f.SIGNATURE
        + f.chunk(b"IHDR", pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 2))
        + good[33:],
    )
    yield (
        "missing-fctl",
        f.header(1, 1, 1)
        + red.control(0)
        + data
        + f.chunk(b"fdAT", pack(">I", 1))
        + end,
    )


def cases():
    refs = f.report()
    examples = (*f.examples(), f.difference())
    by_name = {item[0]: item for item in examples}
    for task in PROGRAMS:
        for example, record in zip(
            examples, [*refs["images"], refs["overlap"]], strict=True
        ):
            name, data, w, h, times, hashes = example
            if task == "png-disposal":
                # Narrow interlaced updates differ in png 0.18.1. Use the
                # equivalent ordinary image for the PNG layout policy.
                plain = by_name[colors.plain_name(name)]
                if plain[2:5] != (w, h, times):
                    raise ValueError("mismatched frame layouts")
                hashes = plain[5]
            for i, (time, digest, deadline) in enumerate(
                zip(times, hashes, record["ends"], strict=True)
            ):
                if name == "overlap" and i == 3 and task == "png-disposal":
                    digest = sha256(bytes(4) + f.GREEN).hexdigest()
                expected = [w, h, len(times), i, deadline, digest]
                yield task, f"{name}-{i}", protocol.pack(data, 1, (time,)), expected
        for name, data in rejects():
            yield task, name, protocol.pack(data, 1, (0,)), None


def write_cases(path):
    rows = [
        [task, name, b64encode(packet).decode(), expected]
        for task, name, packet, expected in cases()
    ]
    path.write_bytes((json.dumps(rows, separators=(",", ":")) + "\n").encode())
