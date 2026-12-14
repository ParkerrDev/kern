"""Replay the compact limits and check that rejected packets remain valid at full size."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from rune.harness import ROOT, TARGETS
from rune.paint.backdrop_cases import _panel
from rune.paint.blur_cases import cases as blur_cases
from rune.paint.build import build, renderer
from rune.paint.capacity import COMPACT, specialize
from rune.paint.kits import with_cached_parent
from rune.paint.replay import check
from rune.paint.scene import pack
from rune.paint.scenes import ZERO, _paint, _scene
from rune.paint.test_coverage import execute

UNIT = (0, 0, 1, 1)
WHITE = (1, 1, 1, 1)
END = _paint(9, ZERO, fill=ZERO, border=ZERO)


def atlases(glyph=(512, 512), image=(512, 512)):
    w, h = glyph
    a, b = image
    mask = _paint(2, UNIT, fill=WHITE, uv=(w - 1, h - 1, 0, 0))
    tile = _paint(7, (1, 0, 1, 1), fill=WHITE, uv=(a - 1, b - 1, 1, 1))
    scene = _scene(mask, tile, size=(2, 1))
    scene["atlas"] = {"width": w, "height": h, "data": bytes(w * h - 1) + b"\xff"}
    texels = bytes(4 * (a * b - 1)) + bytes.fromhex("ff0000ff")
    scene["images"] = {"width": a, "height": b, "data": texels}
    return scene


def records(count):
    layer = _paint(8, ZERO, params=(0, 0, 0), border=ZERO, fill=(0, 0, 0, 1))
    empty = _paint(12, ZERO)
    matrix = [0] * 19 + [1]
    panel = _panel(1, UNIT, matrix=matrix)
    return _scene(layer, *([empty] * (count - 3)), panel, END, size=(1, 1))


def pool(nested):
    # A single destination pixel samples the center of the full linear pool.
    layer = _paint(
        8,
        (0, 0, 512, 512),
        params=(0, 0, 3),
        border=(1 / 512, 0, 0, 1 / 512),
        fill=(0, 0, 0, 1),
        clip=UNIT,
    )
    ink = _paint(0, (255, 255, 2, 2), fill=WHITE, clip=layer["rect"], border=ZERO)
    child = dict(layer, rect=UNIT, params=(0, 8, 0, 1), border=ZERO)
    extra = (child, END) if nested else ()
    return _scene(layer, *extra, ink, END, size=(1, 1))


def boundaries():
    red = bytes.fromhex("ff0000ff")
    dot = _paint(0, (1023, 1023, 1, 1), fill=(1, 0, 0, 1), clip=(0, 0, 1024, 1024))
    yield (
        "last pixel",
        _scene(dot, size=(1024, 1024)),
        bytes(4 * 1024**2 - 4) + red,
        True,
    )
    for size in ((1025, 1), (1, 1025)):
        yield f"canvas {size}", _scene(size=size), bytes(4 * 1025), False
    for size in ((1024, 1), (1, 1024)):
        rect = (0, 0, *size)
        scene = _scene(_panel(2, rect, clip=rect), size=size, clear=(1, 0, 0, 1))
        yield f"pyramid {size}", scene, red * 1024, True

    rgba = bytes.fromhex("ffffffff") + red
    yield "last glyph and image texels", atlases(), rgba, True
    for size in ((513, 1), (1, 513)):
        yield f"glyph {size}", atlases(glyph=size), rgba, False
        yield f"image {size}", atlases(image=size), rgba, False
    for count in (4096, 4097):
        yield f"group {count}", records(count), bytes.fromhex("000000ff"), count == 4096
    yield "layer pool", pool(False), b"\xff" * 4, True
    yield "layer pool + 1", pool(True), b"\xff" * 4, False

    # The fractional blur needs a 57 by 43 layer and 41 by 31 scratch pixels.
    blur, expected = blur_cases()["blur-fractional"]
    yield "blur pool", with_cached_parent(blur, 314, 823), expected, True
    yield "blur pool + 1", with_cached_parent(blur, 451, 573), expected, False


def largest_packet():
    scene = atlases()
    red = [0] * 4 + [1] + [0] * 14 + [1]
    skipped = _panel(1, UNIT, matrix=red, opacity=0)
    scene["primitives"] = [skipped] * 4095 + [_panel(1, UNIT, matrix=red)]
    packet = pack(scene)
    if len(packet) != COMPACT.input_bytes:
        raise AssertionError("compact input envelope does not fit maximum scene")
    return "maximum packet", packet, bytes.fromhex("ff0000ff00000000"), True


def test_compact():
    source, capacity = renderer(compact=True)
    if capacity != 4 * 1024**2:
        raise AssertionError("unexpected compact output size")
    full, _ = renderer()
    for broken in (
        full.replace("count > 65536", "count > 65537"),
        full.replace("count > 65536", "count > 65536 || count > 65536"),
    ):
        try:
            specialize(broken)
        except ValueError:
            continue
        raise AssertionError("missing or ambiguous record guard accepted")
    cases = [
        (name, pack(scene), pixels, fits) for name, scene, pixels, fits in boundaries()
    ]
    cases.append(largest_packet())
    demos = {}
    for arch, runner in TARGETS:
        with TemporaryDirectory() as tmp:
            small, large = Path(tmp) / "compact", Path(tmp) / "full"
            build(
                source,
                arch,
                small,
                input_limit=COMPACT.input_bytes,
                output_limit=capacity,
            )
            build(full, arch, large)
            for name, data, pixels, fits in cases:
                execute([*runner, large], data, pixels, name)
                execute(
                    [*runner, small],
                    data,
                    pixels if fits else b"",
                    name,
                    0 if fits else 64,
                )
            if not demos:
                for name in ("paint", "transforms", "images", "blur", "backdrop"):
                    data = (ROOT / "docs" / (name + ".krs")).read_bytes()
                    demos[name] = data, check([*runner, large], name, data)
            for name, (data, expected) in demos.items():
                execute([*runner, small], data, expected, name, timeout=30)
            print(
                arch,
                len(cases),
                "compact boundaries and five full-size demo comparisons",
            )


if __name__ == "__main__":
    test_compact()
