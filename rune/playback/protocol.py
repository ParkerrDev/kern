"""Validate a complete KAB1 reply and expose read-only, shared mip levels."""

from bisect import bisect_left
from struct import Struct
from typing import NamedTuple

from rune.animated import protocol as wire
from rune.mips.chain import Chain
from rune.mips.protocol import Level

BANK = 48 << 20
HEADER = Struct("<4s5I")
INDEX = Struct("<I")
OUTPUT = (
    HEADER.size + wire.OUTPUT - wire.RESULT.size + INDEX.size * wire.MAX_FRAMES + BANK
)


class Cache(NamedTuple):
    ends: tuple[float, ...]
    samples: tuple[tuple[int, float | None], ...]
    ids: tuple[int, ...]
    layout: tuple[tuple[int, int, int], ...]
    stride: int
    pixels: memoryview

    def texture(self, frame):
        """A view into the retained bytes. A sparse cache can omit this frame."""
        if type(frame) is not int:
            raise KeyError(frame)
        slot = bisect_left(self.ids, frame)
        if slot == len(self.ids) or self.ids[slot] != frame:
            raise KeyError(frame)
        start = self.stride * slot
        return Chain(
            tuple(
                Level(i, w, h, self.pixels[start + pos : start + pos + 4 * w * h])
                for i, (w, h, pos) in enumerate(self.layout)
            )
        )


def unpack(packet):
    if not isinstance(packet, bytes) or not HEADER.size <= len(packet) <= OUTPUT:
        raise ValueError("expected bounded KAB1 bytes")
    magic, w, h, frames, count, saved = HEADER.unpack_from(packet)
    if (
        magic != b"KAB1"
        or not 1 <= min(w, h) <= max(w, h) <= wire.MAX_SIDE
        or not 1 <= saved <= frames <= wire.MAX_FRAMES
        or count > wire.MAX_TIMES
    ):
        raise ValueError("invalid playback header")
    offset = HEADER.size + wire.TIME.size * frames
    table = offset + wire.SAMPLE.size * count
    start = table + INDEX.size * saved
    layout = []
    stride = 0
    for _ in range(max(w, h).bit_length()):
        layout.append((w, h, stride))
        stride += 4 * w * h
        w, h = max(1, w // 2), max(1, h // 2)
    if stride * saved > BANK or len(packet) != start + stride * saved:
        raise ValueError("wrong playback bank size")
    if frames == 1 and not any(packet[HEADER.size : offset]):
        if any(packet[offset:table]):
            raise ValueError("unexpected timing on a still")
        ends, samples = (0.0,), ((0, None),) * count
    else:
        header = wire.RESULT.pack(b"KAR1", frames, count)
        ends, samples = wire.unpack(header + packet[HEADER.size : table])
    ids = tuple(i for (i,) in INDEX.iter_unpack(packet[table:start]))
    expected = tuple(sorted({i for i, _ in samples})) if count else tuple(range(frames))
    if ids != expected:
        raise ValueError("frame index does not match samples")
    return Cache(ends, samples, ids, tuple(layout), stride, memoryview(packet)[start:])
