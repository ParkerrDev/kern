"""Encode Rune's 4 packed clip words for replay tests.

The native instance ABI reserves bit 7 of each offset for stop tables.
The CPU reference uses all eight bits for offsets and has no stop tables.
See rune/LICENSE and Rune 6310d14246e7, rune-paint/src/instance/pack.rs
and rune-ref/src/shader.rs.
"""

import math
import struct

from .srgb import bits, f

ZERO = (0, 0, 0, 0)
STOP_BIAS = 131072


def _vector(values):
    if len(values) != 4 or any(not math.isfinite(x) or abs(x) > 1e6 for x in values):
        raise ValueError("expected four finite clip fields of magnitude at most 1e6")
    return tuple(map(f, values))


def _radii(clip, radii):
    if min(radii) < 0 < max(radii):
        raise ValueError("all clip corners must share the same curve type")
    width = f(clip[2] - clip[0])
    height = f(clip[3] - clip[1])
    half = f(max(0, min(width, height)) * 0.5)
    sizes = [min(abs(r), half) for r in radii]
    sign = 0x80000000 if min(radii) < 0 else 0
    if max(sizes) == 0:
        return 0
    if min(sizes) == max(sizes):
        return sign | bits(sizes[0])
    coarse = max(sizes) > 63.5
    step = 2 if coarse else 0.5
    packed = 0x60000000 | sign | (int(coarse) << 28)
    for i, r in enumerate(sizes):
        packed |= min(127, int(r / step + 0.5)) << (7 * i)
    return packed


def _edge(width, distance, cpu):
    stops = not cpu and width > STOP_BIAS
    if stops:
        width = f(width - STOP_BIAS)
    half = struct.pack("<e", max(-65504, min(width, 65504)))
    # Offsets use the original width before its binary16 conversion.
    fraction = 0.0
    if width and distance > 0:
        fraction = 1.0 if distance >= abs(width) else f(distance / abs(width))
    offset = int(f(f(fraction * (255 if cpu else 127)) + 0.5))
    return half, offset | (0x80 if stops else 0)


def pack_clip(primitive, *, cpu=False):
    """Return four little-endian u32 values for the tail of an instance."""
    clip = _vector(primitive["clip"])
    widths = _vector(primitive.get("fade", ZERO))
    origin = primitive.get("fade_origin")
    origin = clip if origin is None else _vector(origin)
    radii = primitive.get("clip_radii")
    if cpu and radii is None:
        params = primitive.get("params", ZERO)
        if params[1] == 8 and params[3] not in (3, 5):
            radii = primitive["border"]
    radii = ZERO if radii is None else _vector(radii)
    halves = bytearray()
    offsets = 0
    for i, width in enumerate(widths):
        delta = f(clip[i] - origin[i])
        half, offset = _edge(width, delta if i < 2 else -delta, cpu)
        # Rune checks scissor eligibility before packing. Reserve negative
        # zero for nonzero CPU layer widths that round to zero in binary16.
        if (
            cpu
            and primitive.get("params", ZERO)[1] == 8
            and half in (b"\0\0", b"\0\x80")
        ):
            half = b"\0\x80" if width else b"\0\0"
        halves.extend(half)
        offsets |= offset << (8 * i)
    return (*struct.unpack("<II", halves), offsets, _radii(clip, radii))
