"""Compile the Todo canvas consumer with its embedded masks and sRGB tables."""
import argparse
import json
from pathlib import Path
import tempfile

from native.stream import build as stream
from . import curves
from .motion import weights
from .capture import ATLAS, CAPTIONS, HERE, REVISION, WINDOW

PAINT = HERE.parents[1] / "paint"
MAX_INPUT = 4 + 93*60
FRAME = 360*240*4
INPUT_CAP = MAX_INPUT + 9
OUTPUT_CAP = FRAME * 4


def table(name, values):
    numbers = list(map(str, values))
    lines = ["  "+" ".join(numbers[i:i+8]) for i in range(0, len(numbers), 8)]
    return "\n".join([f"list {name} {{", *lines, "}"])


def samples(texels):
    # Seven samples fit in a positive signed word. Each Kern list holds 256 words.
    words = [int.from_bytes(texels[i:i+7], "little") for i in range(0, len(texels), 7)]
    for i in range(0, len(words), 256):
        yield table(f"samples{i//256}", words[i:i+256])


def sample_reader():
    code = ["  proc sample(k) {"]
    for i in range(21):
        code.append(f"    if k<{256*(i+1)} {{ return samples{i}[k-{256*i}]; }}")
    return "\n".join([*code, "    return samples21[k-5376];", "  }"])


def tables():
    font = json.loads(ATLAS.read_text())
    window = json.loads(WINDOW.read_text())
    if (font["revision"] != REVISION or window["revision"] != REVISION or
            tuple(font["runs"]) != CAPTIONS or tuple(window["double"]) != CAPTIONS):
        raise ValueError("wrong Todo glyph fixture")
    texels = bytearray()
    masks = []
    for w, h, data in font["masks"] + window["masks"]:
        pixels = bytes.fromhex(data)
        if len(pixels) != w*h or not (1 <= w <= 32 and 1 <= h <= 32):
            raise ValueError("invalid glyph mask")
        masks.append(len(texels)*1024 + (w-1)*32 + h-1)
        texels.extend(pixels)
    if len(texels) != 38758 or len(masks) != 188:
        raise ValueError("mask or sample bounds changed")
    yield from samples(texels)
    yield table("metrics", masks)
    quads = []

    def append(run):
        start = len(quads)
        for dx, dy, mask in run:
            if not (0 <= mask < len(masks) and -16 <= dx <= 200 and 0 <= dy <= 32):
                raise ValueError("invalid glyph quad")
            quads.append(mask*65536 + dy*256 + dx+16)
        return start

    starts = []
    lengths = [len(run) for run in font["runs"].values()]
    for name in CAPTIONS:
        starts.append(append(font["runs"][name]))
    unit = append(font["digits"])
    for i, name in enumerate(CAPTIONS):
        override = window["labels"].get(name)
        if len(window["double"][name]) != lengths[i] or override and len(override) != lengths[i]:
            raise ValueError("caption length changed")
        starts.append(append(override) if override else starts[i])
    starts.extend(append(run) for run in window["double"].values())
    double = append(window["digits"])
    if (unit, double, len(quads)) != (60, 190, 230) or font["prefix"] != 70824:
        raise ValueError("unexpected caption geometry")
    yield table("run_starts", starts)
    yield table("run_sizes", lengths)
    yield table("digit_starts", [unit, unit, double])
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
    captions = (HERE.parent / "app/state.kn").read_text().split("fn on_press()", 1)[0].replace("fn blue()", "fn accent()")
    scalars = (PAINT / "scalars.kn").read_text()
    numbers = scalars[:scalars.index("  proc field(")]
    numbers += scalars[scalars.index("  proc fmin("):scalars.index("  proc lerp(")]
    numbers += scalars[scalars.index("  proc floor32("):]
    return "\n".join([captions, (PAINT / "srgb.kn").read_text(), *tables(), *curves.tables(table), *weights(table, True),
                      (HERE / "storage.kn").read_text(), sample_reader(), curves.reader(), numbers,
                      *((PAINT / s).read_text() for s in ("alpha.kn", "transfer.kn", "raster.kn", "power.kn")),
                      *((HERE / s).read_text() for s in ("window.kn", "paint.kn", "outline.kn",
                                                        "labels.kn", "blend.kn", "add.kn",
                                                        "layers.kn", "canvas.kn"))])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("-o", type=Path, required=True)
    cli.add_argument("--target", choices=stream.TARGETS, default="x86_64-linux")
    args = cli.parse_args()
    args.o.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.o.parent) as tmp:
        src = Path(tmp) / "pixels.kn"
        src.write_text(compose())
        stream.build(src, args.o, args.target, input_limit=INPUT_CAP, output_limit=OUTPUT_CAP)


if __name__ == "__main__":
    main()
