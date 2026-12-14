"""Compile the Todo canvas consumer with its embedded masks and sRGB tables."""
import argparse
from itertools import chain
import json
from pathlib import Path
import tempfile

from native.stream import build as stream
from .capture import ATLAS, CAPTIONS, HERE, REVISION

PAINT = HERE.parents[1] / "paint"
MAX_INPUT = 4 + 93*60
FRAME = 360*240*4


def table(name, values):
    numbers = list(map(str, values))
    lines = ["  "+" ".join(numbers[i:i+8]) for i in range(0, len(numbers), 8)]
    return "\n".join([f"list {name} {{", *lines, "}"])


def tables():
    font = json.loads(ATLAS.read_text())
    if font["revision"] != REVISION or tuple(font["runs"]) != CAPTIONS:
        raise ValueError("wrong Todo glyph fixture")
    texels = bytearray()
    masks = []
    for w, h, data in font["masks"]:
        pixels = bytes.fromhex(data)
        if len(pixels) != w*h or not (1 <= w <= 16 and 1 <= h <= 16):
            raise ValueError("invalid glyph mask")
        masks.append(len(texels)*256 + (w-1)*16 + h-1)
        texels.extend(pixels)
    if len(texels) != 9668 or len(masks) != 86:
        raise ValueError("update the mask and sample bounds before changing the atlas")
    # Seven samples fit in a positive signed word.
    words = [int.from_bytes(texels[i:i+7], "little") for i in range(0, len(texels), 7)]
    for i in range(0, len(words), 256):
        yield table(f"samples{i//256}", words[i:i+256])
    yield table("metrics", masks)
    starts = [0]
    for run in font["runs"].values():
        starts.append(starts[-1]+len(run))
    if starts[-1] != 60 or font["prefix"] != 70824:
        raise ValueError("unexpected caption geometry")
    yield table("ranges", starts)
    quads = []
    for dx, dy, mask in chain(*font["runs"].values(), font["digits"]):
        if not (0 <= mask < len(font["masks"]) and -16 <= dx <= 200 and 0 <= dy <= 16):
            raise ValueError("invalid glyph quad")
        quads.append(mask*65536 + dy*256 + dx+16)
    yield table("quads", quads)
    if len(font["advances"]) != 10 or len(font["digits"]) != 40:
        raise ValueError("missing digits")
    if not all(10829 <= a <= 17199 for a in font["advances"]):
        raise ValueError("digit advance outside proved range")
    if not all(-1547 <= k <= 520 for k in font["kerning"].values()):
        raise ValueError("digit pair adjustment outside proved range")
    yield table("advances", font["advances"])
    yield table("adjust", (2048+font["kerning"].get(f"{i:02}", 0) for i in range(100)))
    yield f'fn prefix_width()={font["prefix"]}'


def compose():
    captions = (HERE.parent / "app/state.kn").read_text().split("fn background()", 1)[0]
    return "\n".join([captions, (PAINT / "srgb.kn").read_text(), *tables(),
                      (HERE / "storage.kn").read_text(),
                      *((PAINT / s).read_text() for s in ("alpha.kn", "transfer.kn", "raster.kn")),
                      (HERE / "paint.kn").read_text(), (HERE / "canvas.kn").read_text()])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("-o", type=Path, required=True)
    cli.add_argument("--target", choices=stream.TARGETS, default="x86_64-linux")
    args = cli.parse_args()
    args.o.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.o.parent) as tmp:
        src = Path(tmp) / "pixels.kn"
        src.write_text(compose())
        stream.build(src, args.o, args.target, input_limit=MAX_INPUT+1, output_limit=FRAME)


if __name__ == "__main__":
    main()
