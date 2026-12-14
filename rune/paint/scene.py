"""Encode a Rune CPU JSON scene for the standalone Kern renderer."""

import argparse
import json
import struct
import subprocess
import sys
from pathlib import Path

from . import pages
from .capacity import COMPACT, FULL
from .packing import pack_clip
from .srgb import f

HEADER = struct.Struct("<4s5I4f")
RECORD = struct.Struct("<28f4I")
FIELDS = ("rect", "radii", "fill", "border", "params", "uv", "clip")


def components(vector, size, name):
    if len(vector) != size or any(
        type(x) not in (int, float) or not abs(x) <= 1e6 for x in vector
    ):
        raise ValueError(f"expected {size} bounded numeric {name} values")
    return tuple(map(f, vector))


def record(primitive, *, cpu=True, native_turn=False):
    turn = primitive.get("turn")
    values = [v for name in FIELDS for v in components(primitive[name], 4, name)]
    plain = values[17] == 8 and values[19] == 0
    if values[17] == 8 and values[19] not in (3, 5):
        if values[19] not in (0, 1) or min(values[12:16]) < 0 < max(values[12:16]):
            raise ValueError("invalid layer mode or mixed clip curves")
        if native_turn:
            if primitive.get("clip_radii") is None:
                primitive = dict(primitive, clip_radii=values[12:16])
            values[12:16] = [0] * 4
    if turn is not None:
        angle, x, y = components(turn, 3, "turn")
        if not plain or angle == 0:
            raise ValueError("expected a nonzero angle and pivot on a plain layer")
        values[12:16] = [0, angle, x, y]
    base = RECORD.pack(*values, *pack_clip(primitive, cpu=cpu))
    filtered = values[17] == 13 and values[18] == 1
    if filtered != ("matrix" in primitive):
        raise ValueError("a backdrop matrix requires kind 13 and the filter flag")
    if filtered:
        return base + struct.pack(
            "<20f", *components(primitive["matrix"], 20, "matrix")
        )
    return base


def image_bytes(images, side=FULL.atlas):
    w, h = images["width"], images["height"]
    if not (type(w) is int and type(h) is int and 1 <= w <= side and 1 <= h <= side):
        raise ValueError("invalid image atlas dimensions")
    data = images["data"]
    if len(data) != 4 * w * h:
        raise ValueError("invalid image atlas data length")
    return struct.pack("<II", w, h) + bytes(data)


def pack(scene, *, cpu=True, compact=False):
    w, h = scene["width"], scene["height"]
    primitives = scene["primitives"]
    if "textures" in scene or any("texture" in item for item in primitives):
        raise ValueError("named textures require mip preparation with --mips")
    count = len(primitives)
    limits = COMPACT if compact else FULL
    if not (
        1 <= w <= limits.side
        and 1 <= h <= limits.side
        and count <= limits.records
        and w * h * count <= 67108864
    ):
        raise ValueError("canvas or work limit exceeded")
    atlas = scene["atlas"]
    aw, ah = atlas["width"], atlas["height"]
    if not (
        1 <= aw <= limits.atlas
        and 1 <= ah <= limits.atlas
        and len(atlas["data"]) == aw * ah
    ):
        raise ValueError("invalid atlas dimensions or data length")
    paged = "pages" in scene
    if paged:
        if "images" in scene:
            raise ValueError("use either pages or a single images atlas")
        images = pages.encode(scene["pages"], pages.profile(compact))
    else:
        images = (
            image_bytes(scene["images"], limits.atlas) if "images" in scene else b""
        )
    filtered = False
    backdrop = False
    for item in primitives:
        _, kind, sigma, _ = components(item["params"], 4, "params")
        if kind == 13:
            backdrop = True
        if kind == 8 and sigma > 0:
            filtered = True
        if kind == 7 and paged and item["params"][0] not in range(len(scene["pages"])):
            raise ValueError("image page must be an integer index into pages")
        if kind == 7 and not images:
            raise ValueError("image record needs an RGBA atlas")
    native_turn = (
        backdrop
        or bool(images)
        or filtered
        or not cpu
        or any(p.get("turn") is not None for p in primitives)
    )
    tag = b"KRI1" if not cpu else (b"KRS2" if native_turn else b"KRS1")
    if filtered:
        tag = b"KRS3" if cpu else b"KRI2"
    if images:
        tag = b"KRS4" if cpu else b"KRI3"
    if backdrop:
        tag = b"KRS5" if cpu else b"KRI4"
        images = images or bytes(8)
    if paged:
        tag = pages.CPU if cpu else pages.DEVICE
    header = HEADER.pack(tag, w, h, count, aw, ah, *scene["clear"])
    return (
        header
        + bytes(atlas["data"])
        + images
        + b"".join(record(p, cpu=cpu, native_turn=native_turn) for p in primitives)
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path)
    parser.add_argument(
        "--native-clip", action="store_true", help="use seven-bit Rune instance offsets"
    )
    parser.add_argument(
        "--mips", type=Path, help="Kern mip executable for named textures"
    )
    parser.add_argument(
        "--compact", action="store_true", help="fit the compact Paint image page"
    )
    parser.add_argument(
        "--pages", action="store_true", help="place named textures across image pages"
    )
    args = parser.parse_args()
    try:
        scene = json.loads(args.scene.read_bytes())
        if args.mips:
            from rune.mips.scene import prepare

            profile = COMPACT if args.compact else FULL
            scene = prepare(
                scene, [args.mips.resolve()], profile.atlas, pages=args.pages
            )
        elif args.pages and "pages" not in scene:
            parser.error(
                "--pages requires named textures with --mips or explicit pages"
            )
        elif args.compact and "pages" not in scene:
            parser.error("--compact requires --mips or explicit pages")
        sys.stdout.buffer.write(
            pack(scene, cpu=not args.native_clip, compact=args.compact)
        )
    except (
        OSError,
        TypeError,
        KeyError,
        ValueError,
        OverflowError,
        struct.error,
        subprocess.TimeoutExpired,
    ) as error:
        parser.error(str(error))
