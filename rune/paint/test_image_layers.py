"""Check image draws through compositing, projection, filtering and glyph masks."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import TARGETS
from rune.paint.blur_cases import cases as blur_cases
from rune.paint.build import build, unit
from rune.paint.image_cases import NEAREST, TINT
from rune.paint.image_cases import cases as image_cases
from rune.paint.scene import pack
from rune.paint.scenes import ZERO, _paint, _scene, scenes
from rune.paint.test_coverage import execute


def tinted(frame):
    # A tinted opaque texel has the same coverage as a borderless solid box.
    # Surround it with transparent texels to expose any cross-slot filtering.
    data = [0] * 36
    data[16:20] = [61, 121, 7, 255]
    draws = [
        dict(p, params=(0, 7, TINT, 1), uv=(1, 1, 1, 1)) if p["params"][1] == 0 else p
        for p in frame["primitives"]
    ]
    return dict(frame, primitives=draws, images={"width": 3, "height": 3, "data": data})


def equivalents():
    captures = json.loads((HERE / "frames.json").read_bytes())["cases"]
    corpus = dict(scenes())
    for name in (
        "layer-opacity",
        "layer-fractional",
        "layer-hole",
        "layer-fade",
        "layer-stack",
        "layer-nested-add",
        "layer-nested-clip",
        "layer-affine-shear",
        "layer-project-horizon",
        "layer-project-fade",
        "layer-turn-quarter",
        "layer-turn-negative-source",
        "layer-turn-cached",
        "layer-turn-depth",
        "layer-turn-reuse",
        "layer-project-affine-turn",
    ):
        yield name, tinted(corpus[name]), bytes.fromhex(captures[name]["rgba"])
    for name, (frame, expected) in blur_cases().items():
        yield name, tinted(frame), expected


def reflected():
    # A unit reflection maps pixel centers onto pixel centers.
    for name, (frame, pixels) in image_cases().items():
        if name not in {"image-bilinear", "image-repeat", "image-mirror", "image-p3"}:
            continue
        w, h = frame["width"], frame["height"]
        canvas = (0, 0, w, h)
        layer = _paint(
            8,
            ZERO,
            clip=canvas,
            params=(0, 0, 3),
            fill=(0, 0, 0, 1),
            border=(-1, 0, 0, 1),
            uv=(w, 0, 0, 0),
        )
        end = _paint(9, ZERO, clip=canvas, fill=ZERO, border=ZERO)
        draws = [layer, *frame["primitives"], end]
        stride = 4 * w
        rows = (pixels[i : i + stride] for i in range(0, len(pixels), stride))
        mirrored = b"".join(
            row[x : x + 4] for row in rows for x in reversed(range(0, stride, 4))
        )
        yield name, dict(frame, primitives=draws), mirrored


def mixed_atlases(cmd, cpu):
    # Draw two images from different slots with a binary glyph between them.
    # The last draw must overwrite the right half of the glyph.
    rect = (0, 0, 4, 2)
    red, green, blue = (255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255)
    image = _paint(7, rect, params=(0, NEAREST, 0), fill=(0, 0, 0, 1), uv=(0, 0, 1, 1))
    glyph = _paint(2, rect, fill=(0, 1, 0, 1))
    right = dict(image, clip=(2, 0, 4, 2), uv=(1, 0, 1, 1))
    layer = _paint(8, ZERO, fill=(0, 0, 0, 1), border=ZERO, params=(0, 0, 0))
    end = _paint(9, ZERO, fill=ZERO, border=ZERO)
    frame = _scene(layer, image, glyph, right, end, size=(4, 2))
    frame["atlas"] = {"width": 4, "height": 2, "data": [0, 255, 255, 0, 255, 0, 0, 255]}
    frame["images"] = {"width": 2, "height": 1, "data": red + blue}
    expected = bytes(red + green + blue + blue + green + red + blue + blue)
    execute(cmd, pack(frame, cpu=cpu), expected, ("mixed atlas", cpu))
    # An invalid slot in a hidden layer must still abort the whole stream.
    hidden = dict(layer, fill=ZERO)
    invalid = dict(right, uv=(1, 0, 2, 1))
    frame["primitives"] = [image, hidden, invalid, end]
    execute(cmd, pack(frame, cpu=cpu), b"", ("hidden invalid slot", cpu), status=64)


def test_image_layers():
    corpus = [*equivalents(), *reflected()]
    for arch, runner in TARGETS:
        with TemporaryDirectory() as tmp:
            exe = Path(tmp) / "paint"
            build(unit(), arch, exe)
            cmd = [*runner, exe]
            for cpu in (True, False):
                for name, frame, expected in corpus:
                    execute(cmd, pack(frame, cpu=cpu), expected, (name, cpu))
                mixed_atlases(cmd, cpu)
            print(
                arch,
                len(corpus),
                "image layer comparisons and mixed atlas checks per clip format",
            )


if __name__ == "__main__":
    test_image_layers()
