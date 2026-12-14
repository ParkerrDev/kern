"""Capture Rune's binary32 edge coverage and composited RGBA8 frames.

Regenerate from the Kern root with the CPU renderer and verify the complete
RGBA reports against its independent full-frame render.

    uv run --with blake3==1.0.8 python -B -m rune.paint.capture_coverage \
        .research/rune --verify-frames > build/coverage.json
    cmp rune/paint/coverage.json build/coverage.json
"""

import argparse
import json
import struct
import subprocess
import tempfile
from pathlib import Path

if __package__:
    from . import srgb
    from .capture import HEIGHT, REVISION, WIDTH, primitive, reference
else:
    import srgb
    from capture import HEIGHT, REVISION, WIDTH, primitive, reference


def triangle(points, mask, opacity=1.0, rgb=None):
    layer = {"points": points, "mask": mask, "opacity": opacity}
    if rgb is not None:
        layer["rgb"] = rgb
    return layer


def scenes():
    integer = [(1, 6), (4, 1), (8, 7)]
    fractional = [(1.5, 0.5), (3.75, 7.25), (7.5, 2.5)]
    clipped = [(-2.5, 3), (10, -1), (6.25, 9.5)]
    for label, points in [
        ("integer", integer),
        ("fractional", fractional),
        ("reverse", fractional[::-1]),
        ("clipped", clipped),
        ("collinear", [(1, 1), (3, 3), (6, 6)]),
        ("repeated", [(2, 1), (2, 1), (4, 7)]),
        ("short", [(1.5, 1.5), (1.5, 1.5 + 2**-21), (7, 5)]),
    ]:
        for mask in range(8):
            yield f"{label}-{mask}", [triangle(points, mask)]

    # Row zero includes nonzero fragment contributions below half a byte.
    edge = 1 - 1 / 1024
    yield "sub-byte", [triangle([(0, edge), (8, edge), (4, 7)], 7)]

    # Only exterior edges are softened, leaving the shared diagonal hard.
    square = [
        triangle([(1, 1), (7, 1), (7, 7)], 3),
        triangle([(7, 7), (1, 7), (1, 1)], 3),
    ]
    yield "shared", square
    yield "shared-reverse", square[::-1]
    stack = [
        triangle(clipped, 7, 0.5),
        triangle(fractional, 5, 0.625),
        triangle(integer, 3, 0.25),
    ]
    yield "over", stack
    yield "over-reverse", stack[::-1]
    yield "rounding", [triangle(clipped, 7, 1 / 256)] * 4

    # Linear channels straddle the encode threshold. Their resolved bytes
    # 10 and 11 exercise opposite branches of the next layer's sRGB decode.
    low = triangle(clipped, 7, rgb=[3 / 1024, 7 / 2048, 1])
    yield "dark-blue", [low]
    yield "dark-overlay", [low, triangle(integer, 6, 0.5, [0, 0, 0])]
    yield "bright", [triangle(fractional, 7, rgb=[1, 0.75, 0.0031308])]
    colors = [
        triangle(clipped, 4, 0.875, [0, 0.125, 0.875]),
        triangle(integer, 7, 0.5, [0.5, 0, 1 / 512]),
        triangle(fractional, 3, 0.375, [1 / 128, 0.375, 0]),
    ]
    yield "colors", colors
    yield "colors-reverse", colors[::-1]
    yield "faint-red", [triangle(clipped, 7, 1 / 1024, [1 / 1024, 0, 0])]
    yield (
        "fractional-clip",
        [
            {**colors[0], "clip": [1.25, 2.5, 6.75, 5.875]},
            {**colors[1], "clip": [0.5, 0.5, 3.5, 4.5]},
        ],
    )
    yield (
        "quad-bounds",
        [
            {**colors[0], "rect": [2.5, 2.5, 1, 2]},
            {**colors[1], "rect": [4.25, 3.875, 0.5, 0.125]},
        ],
    )
    # Independent split of the concave arrow in arrow.kn. The shared
    # diagonal CA stays hard on both faces.
    yield (
        "arrow",
        [
            triangle([(3, 4), (1, 1), (8, 4)], 3),
            triangle([(8, 4), (1, 7), (3, 4)], 3),
        ],
    )


def instance(node, layer):
    shape = primitive(node, layer["points"])
    shape["params"][0] = layer["mask"]
    for field in ("clip", "rect"):
        if field in layer:
            shape[field] = layer[field]
    opacity = layer["opacity"]
    shape["fill"] = [*layer.get("rgb", [opacity] * 3), opacity]
    return shape


def inspect(binary, file, x, y):
    raw = subprocess.check_output(
        [binary, "--scene", file, "--inspect-pixel", f"{x},{y}"], timeout=10
    )
    pixel = json.loads(raw)
    if (
        (pixel["x"], pixel["y"]) != (x, y)
        or not pixel["in_bounds"]
        or not pixel["complete"]
        or pixel["unsupported"]
        or pixel["contributors_truncated"]
    ):
        raise ValueError(f"incomplete pixel report at {x},{y}")
    return pixel


def verify_frame(binary, file, rgba):
    from blake3 import blake3

    actual = subprocess.check_output([binary, "--scene", file], text=True, timeout=10)
    if actual.strip() != "blake3=" + blake3(rgba).hexdigest():
        raise ValueError("pixel reports disagree with Rune's full frame")


def render(binary, file, name, layers, verify):
    scene = {
        "width": WIDTH,
        "height": HEIGHT,
        "clear": [0] * 4,
        "primitives": [instance(i, t) for i, t in enumerate(layers, 1)],
        "atlas": {"width": 1, "height": 1, "data": [0]},
    }
    file.write_text(json.dumps(scene))
    rgba = bytearray()
    coverage = []
    for y in range(HEIGHT):
        for x in range(WIDTH):
            pixel = inspect(binary, file, x, y)
            rgba.extend(pixel["resolved_rgba"])
            if len(layers) == 1 and layers[0]["opacity"] == 1.0:
                # Rune omits zero contributions. A positive one can still
                # round to zero in the resolved byte, so keep both measures.
                hit = pixel["last_contributor"]
                alpha = hit["alpha"] if hit else 0.0
                coverage.append(struct.unpack("<I", struct.pack("<f", alpha))[0])
    if verify:
        verify_frame(binary, file, rgba)
    case = {"name": name, "triangles": layers, "rgba": rgba.hex()}
    if coverage:
        case["coverage"] = coverage
    return case


def verify_channels(binary, file):
    scene = {
        "width": 1,
        "height": 1,
        "primitives": [],
        "atlas": {"width": 1, "height": 1, "data": [0]},
    }

    def check(clear, expected):
        scene["clear"] = clear
        file.write_text(json.dumps(scene))
        actual = inspect(binary, file, 0, 0)["resolved_rgba"]
        if actual != expected:
            raise ValueError((clear, expected, actual))

    # Check the predicted step and both adjacent binary32 words using
    # Rune's own clear pass, independent of the triangle shader.
    for i in range(1, 256):
        step = srgb.threshold(i)
        rgb = [srgb.value(step + d) for d in (-1, 0, 1)]
        check([*rgb, 1.0], [i - 1, i, i, 255])
        half = srgb.bits((i - 0.5) / 255)
        for delta in (-1, 0, 1):
            alpha = srgb.value(half + delta)
            check([0, 0, 0, alpha], [0, 0, 0, int(srgb.f(255 * alpha) + 0.5)])
    for i in range(256):
        check([srgb.decode(i), 0, 1, 1], [i, 0, 255, 255])


def capture(binary, verify=False):
    header = {"revision": REVISION, "width": WIDTH, "height": HEIGHT}
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / "scene.json"
        if verify:
            verify_channels(binary, file)
        cases = [
            json.dumps(
                render(binary, file, name, layers, verify), separators=(",", ":")
            )
            for name, layers in scenes()
        ]
    return json.dumps(header)[:-1] + ', "cases": [\n' + ",\n".join(cases) + "\n]}\n"


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("--target-dir", type=Path, default=Path("build/rune-ref"))
    cli.add_argument("--verify-frames", action="store_true")
    args = cli.parse_args()
    renderer = reference(args.source, args.target_dir.resolve())
    print(capture(renderer, args.verify_frames), end="")
