"""Binary inputs and outputs for Rune's portable mip task."""

import struct
from typing import NamedTuple

REQUEST = struct.Struct("<4s3I2fI")
RESULT = struct.Struct("<4s4I")
MODES = {"all": 0, "linear": 1, "nearest": 2}
MAX_SIDE = 8192


class Level(NamedTuple):
    index: int
    width: int
    height: int
    pixels: memoryview


def pack(width, height, rgba, mode="all", drawn=(0, 0), limit=0):
    if any(type(n) is not int or not 1 <= n <= MAX_SIDE for n in (width, height)):
        raise ValueError("expected positive source dimensions up to 8192")
    if len(rgba) != 4 * width * height:
        raise ValueError("expected four RGBA bytes per pixel")
    if (
        mode not in MODES
        or len(drawn) != 2
        or type(limit) is not int
        or not 0 <= limit < 2**32
    ):
        raise ValueError("invalid filter, draw size or device limit")
    header = REQUEST.pack(
        b"KMP1", width, height, MODES[mode], *map(float, drawn), limit
    )
    if mode == "all" and any(header[16:]):
        raise ValueError("chain requests do not take a draw size or limit")
    return header + bytes(rgba)


def levels(packet, width, height, mode):
    if len(packet) < RESULT.size or mode not in MODES:
        raise ValueError("missing mip result or invalid filter")
    magic, first, count, w, h = RESULT.unpack_from(packet)
    if magic != b"KMO1" or not (1 <= width <= MAX_SIDE and 1 <= height <= MAX_SIDE):
        raise ValueError("invalid mip result or source dimensions")
    depth = max(width, height).bit_length()
    if (
        first >= depth
        or (mode == "all" and first != 0)
        or count != (depth if mode == "all" else 1)
    ):
        raise ValueError("unexpected returned mip range")
    if (w, h) != (max(1, width >> first), max(1, height >> first)):
        raise ValueError("mip dimensions disagree with source")
    data = memoryview(packet)
    result = []
    pos = RESULT.size
    for index in range(first, first + count):
        end = pos + w * h * 4
        result.append(Level(index, w, h, data[pos:end]))
        pos = end
        w, h = max(1, w // 2), max(1, h // 2)
    if pos != len(packet):
        raise ValueError("truncated or trailing mip pixels")
    return result
