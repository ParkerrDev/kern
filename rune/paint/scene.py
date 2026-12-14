"""Encode a Rune CPU JSON scene for the standalone Kern renderer."""

import argparse
import json
import struct
import sys
from pathlib import Path

from .packing import pack_clip

HEADER = struct.Struct("<4s5I4f")
RECORD = struct.Struct("<28f4I")
FIELDS = ("rect", "radii", "fill", "border", "params", "uv", "clip")


def record(primitive, *, cpu=True):
    if primitive.get("turn") is not None:
        raise ValueError("layer transforms require a compositor")
    values = []
    for name in FIELDS:
        field = primitive[name]
        if len(field) != 4:
            raise ValueError(f"expected four {name} values")
        values.extend(field)
    return RECORD.pack(*values, *pack_clip(primitive, cpu=cpu))


def pack(scene, *, cpu=True):
    w, h = scene["width"], scene["height"]
    primitives = scene["primitives"]
    count = len(primitives)
    if not (
        1 <= w <= 4096
        and 1 <= h <= 4096
        and count <= 65536
        and w * h * count <= 67108864
    ):
        raise ValueError("canvas or work limit exceeded")
    atlas = scene["atlas"]
    aw, ah = atlas["width"], atlas["height"]
    if not (1 <= aw <= 2048 and 1 <= ah <= 2048 and len(atlas["data"]) == aw * ah):
        raise ValueError("invalid atlas dimensions or data length")
    header = HEADER.pack(
        b"KRS1" if cpu else b"KRI1", w, h, count, aw, ah, *scene["clear"]
    )
    return (
        header + bytes(atlas["data"]) + b"".join(record(p, cpu=cpu) for p in primitives)
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path)
    parser.add_argument(
        "--native-clip", action="store_true", help="use seven-bit Rune instance offsets"
    )
    args = parser.parse_args()
    try:
        sys.stdout.buffer.write(
            pack(json.loads(args.scene.read_bytes()), cpu=not args.native_clip)
        )
    except (
        OSError,
        TypeError,
        KeyError,
        ValueError,
        OverflowError,
        struct.error,
    ) as error:
        parser.error(str(error))
