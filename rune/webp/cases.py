"""Portable WebP frame requests with pinned timing and pixel results."""

import json
from base64 import b64encode
from hashlib import sha256
from struct import pack

from rune.animated import protocol
from rune.webp import fixtures as f

PROGRAMS = ("webp",)


def rejects():
    yield from f.invalid()
    sample = (f.FIXTURES / "simple.webp").read_bytes()
    header = sample[12:44]
    start = sample.index(b"VP8L")
    size = int.from_bytes(sample[start + 4 : start + 8], "little")
    payload = sample[start + 8 : start + 8 + size]
    frame = sample[52:start]
    still = f.chunk(b"VP8L", payload)
    body = sample[44:]
    for name, content in (
        ("missing-anim", header[:18] + body),
        ("duplicate-anim", header + header[18:] + body),
        ("empty", header),
        ("still-in-animation", header + still),
        ("truncated-vp8l", f.chunk(b"VP8L", payload[:6])),
        ("trailing-code", f.chunk(b"VP8L", payload + b"\0")),
        ("duplicate-still", still + still),
        ("lossy", f.chunk(b"VP8 ", bytes(20))),
        ("alpha-chunk", f.chunk(b"ALPH", bytes(4)) + still),
        (
            "bad-second",
            header + body + f.chunk(b"ANMF", frame + f.chunk(b"VP8L", payload[:5])),
        ),
        ("duplicate-payload", header + f.chunk(b"ANMF", frame + still + still)),
        ("extra-byte", header + body + b"x"),
        ("nonzero-pad", header + body + f.chunk(b"junk", b"x")[:-1] + b"x"),
        ("declared-size", still[:4] + bytes([255]) * 4 + payload),
        ("oversize", f.chunk(b"VP8L", payload[:1] + pack("<I", 2048) + payload[5:])),
    ):
        yield name, f.chunk(b"RIFF", b"WEBP" + content)
    for name, offset, replacement in (
        ("reserved-flag", 20, b"\x80"),
        ("reserved-byte", 21, b"\x01"),
        ("oversize-canvas", 24, f.u24(2048)),
        ("no-animation", 20, b"\x10"),
        ("reserved-frame", 67, b"\x04"),
        ("riff-length", 4, pack("<I", len(sample))),
    ):
        yield name, sample[:offset] + replacement + sample[offset + len(replacement) :]


def stills():
    for (name, data, _, _, _, _), (_, _, _, frames) in zip(
        f.examples(), f.animations(), strict=True
    ):
        start = data.index(b"VP8L")
        length = int.from_bytes(data[start + 4 : start + 8], "little")
        chunk = data[start : start + 8 + length + length % 2]
        first = frames[0]
        yield name, f.chunk(b"RIFF", b"WEBP" + chunk), first


def cases():
    for example, ref in zip(f.examples(), f.report()["images"], strict=True):
        name, data, w, h, times, hashes = example
        for index, (time, digest, deadline) in enumerate(
            zip(times, hashes, ref["ends"], strict=True)
        ):
            expected = [w, h, len(times), index, deadline, digest]
            yield "webp", f"{name}-{index}", protocol.pack(data, 1, (time,)), expected
    for name, data, image in stills():
        expected = [image.w, image.h, 1, 0, None, sha256(image.rgba).hexdigest()]
        yield "webp", "still-" + name, protocol.pack(data, 1, (0,)), expected
    for name, data in rejects():
        yield "webp", name, protocol.pack(data, 1, (0,)), None


def write_cases(path):
    rows = [
        [task, name, b64encode(packet).decode(), expected]
        for task, name, packet, expected in cases()
    ]
    path.write_bytes((json.dumps(rows, separators=(",", ":")) + "\n").encode())
