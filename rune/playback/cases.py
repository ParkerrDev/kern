"""Offline playback probes. Digests cover timing, retained indices and every mip."""

import json
from hashlib import sha256
from pathlib import Path

from rune.animated import capture, gif_capture
from rune.animated import protocol as wire
from rune.apng import fixtures as png
from rune.webp import cases as webp_cases
from rune.webp import fixtures as webp

REFERENCE = Path(__file__).with_name("reference.json")


def images():
    for codec, rows in (
        ("gif", gif_capture.examples()),
        ("apng", png.examples()),
        ("apng", [png.difference()]),
        ("webp", webp.examples()),
    ):
        for name, *values in rows:
            yield codec, f"{codec}/{name}", *values


def requests(times):
    yield "all", 0, ()
    yield "backwards", 0, (*reversed(times), times[0], times[-1])
    yield "sparse", 2, (times[-1], -1.0, times[-1], 1e6)


def invalid():
    for codec, rows in (("apng", png.invalid()), ("webp", webp_cases.rejects())):
        for name, data in rows:
            yield f"{codec}/{name}", wire.pack(data, 1, (0.0,))
    _, single = next(gif_capture.containers())
    valid = wire.pack(single, 0, (0.0,))
    yield "short", valid[:-1]
    yield "long", valid + b"x"
    yield "nonfinite", valid[:-8] + wire.TIME.pack(float("inf"))
    yield "gif/truncated", wire.pack(single[:-3])
    # A valid first image cannot be returned if the next frame is corrupt.
    yield (
        "gif/late",
        wire.pack(single[:-1] + single[len(gif_capture.screen(1, 1)) : -3], 1, (0.0,)),
    )
    _, animation = next(png.containers())
    yield "apng/late", wire.pack(animation[:-1] + bytes([animation[-1] ^ 1]), 1, (0.0,))


def cases():
    ref = json.loads(REFERENCE.read_bytes())
    if ref["rune"] != capture.REVISION:
        raise ValueError("playback revision mismatch")
    rows = ref["images"]
    for _, name, data, w, h, times, _ in images():
        row = rows.pop(name)
        if row.pop("source") != sha256(data).hexdigest():
            raise ValueError(f"changed image {name}")
        for label, plays, stamps in requests(times):
            yield f"{name}/{label}", wire.pack(data, plays, stamps), row.pop(label)
        if row:
            raise ValueError(f"unexpected capture for {name}")
    if rows:
        raise ValueError("missing images")
    for name, packet in invalid():
        yield f"reject/{name}", packet, None
