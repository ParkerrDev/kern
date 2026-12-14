"""Bounded image timing requests and frame selection results."""

from math import isfinite
from struct import Struct, iter_unpack
from typing import NamedTuple

REQUEST = Struct("<4sIII")
RESULT = Struct("<4sII")
TIME = Struct("<d")
SAMPLE = Struct("<IId")
MAX_BYTES = 16 << 20
MAX_SIDE = 2048
MAX_FRAMES = 65536
MAX_TIMES = 65536
GIF_OUTPUT = REQUEST.size + SAMPLE.size + MAX_SIDE**2 * 4
INPUT = REQUEST.size + MAX_BYTES + MAX_TIMES * TIME.size
OUTPUT = RESULT.size + MAX_FRAMES * TIME.size + MAX_TIMES * SAMPLE.size


def pack(data, plays=0, times=()):
    if not isinstance(data, bytes) or len(data) > MAX_BYTES:
        raise ValueError("expected at most 16 MiB of image bytes")
    if type(plays) is not int or not 0 <= plays < 2**32:
        raise ValueError("expected a u32 play count, zero for unlimited")
    if len(times) > MAX_TIMES or not all(isfinite(t) for t in times):
        raise ValueError("expected at most 65536 finite times")
    return (
        REQUEST.pack(b"KAT1", len(data), plays, len(times))
        + data
        + b"".join(TIME.pack(t) for t in times)
    )


def checked_sample(count, index, active, deadline):
    if index >= count or active > 1 or not isfinite(deadline):
        raise ValueError("invalid sample")
    if active and deadline <= 0 or not active and (index != count - 1 or deadline != 0):
        raise ValueError("invalid next change")
    return index, deadline if active else None


class Frame(NamedTuple):
    width: int
    height: int
    count: int
    index: int
    deadline: float | None
    rgba: bytes

    def texture(self):
        return {"width": self.width, "height": self.height, "data": self.rgba}


def frame(packet):
    start = REQUEST.size + SAMPLE.size
    if len(packet) < start:
        raise ValueError("missing GIF header")
    tag, w, h, n = REQUEST.unpack_from(packet)
    if (
        tag != b"KAG1"
        or not 1 <= n <= MAX_FRAMES
        or not 1 <= min(w, h) <= max(w, h) <= MAX_SIDE
    ):
        raise ValueError("invalid GIF dimensions or frame count")
    if len(packet) != start + w * h * 4:
        raise ValueError("wrong RGBA length")
    index, change = checked_sample(n, *SAMPLE.unpack_from(packet, REQUEST.size))
    return Frame(w, h, n, index, change, packet[start:])


def unpack(packet):
    if len(packet) < RESULT.size:
        raise ValueError("missing timing header")
    tag, count, queries = RESULT.unpack_from(packet)
    start = RESULT.size + count * TIME.size
    if (
        tag != b"KAR1"
        or count > MAX_FRAMES
        or queries > MAX_TIMES
        or len(packet) != start + queries * SAMPLE.size
    ):
        raise ValueError("invalid timing header or length")
    ends = tuple(t for (t,) in iter_unpack(TIME.format, packet[RESULT.size : start]))
    previous = 0.0
    for t in ends:
        if not isfinite(t) or t <= previous:
            raise ValueError("expected increasing frame ends")
        previous = t
    samples = tuple(
        checked_sample(count, *item)
        for item in iter_unpack(SAMPLE.format, packet[start:])
    )
    return ends, samples
