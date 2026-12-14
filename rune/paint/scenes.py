"""Small Rune CPU scenes for per-pixel capture and replay."""

import math

ZERO = (0, 0, 0, 0)
BLUE = (0.03125, 0.25, 0.625, 0.75)
RED = (0.5, 0.0625, 0, 0.5)
GREEN = (0.125, 0.875, 0.25, 1)
INK = (0.003, 0.03125, 0.125, 1)
BOX = (0.75, 1.25, 7.5, 5.5)
CANVAS = (0, 0, 9, 8)
CORNERS = (0, 1.25, 3, 2)
SMOOTH = (-2, -1.5, -4, 0)
LINE = (1.5, 1.25, 7, 6.75)

# Distinct edge texels expose out-of-atlas loads and reversed coordinates.
TEXELS = (
    (0, 1, 4, 16, 32),
    (255, 192, 128, 64, 0),
    (100, 101, 102, 103, 104),
    (0, 254, 0, 255, 3),
    (128, 48, 224, 24, 0),
)


def _paint(
    kind,
    rect=BOX,
    *,
    radii=ZERO,
    fill=BLUE,
    border=RED,
    params=(0, 0, 1),
    uv=ZERO,
    clip=CANVAS,
    fade=ZERO,
    **extra,
):
    first, softness, last = params
    fields = dict(
        rect=rect,
        radii=radii,
        fill=fill,
        border=border,
        params=(first, kind, softness, last),
        uv=uv,
        clip=clip,
        fade=fade,
        **extra,
    )
    return {key: list(vector) for key, vector in fields.items()}


def _scene(*items, size=(9, 8), clear=ZERO):
    atlas = {"width": 1, "height": 1, "data": [0]}
    if any(item["params"][1] == 2 for item in items):
        atlas = {"width": 5, "height": 5, "data": [v for row in TEXELS for v in row]}
    return {
        "width": size[0],
        "height": size[1],
        "clear": list(clear),
        "atlas": atlas,
        "primitives": [
            dict(item, node=i, source="paint") for i, item in enumerate(items, 1)
        ],
    }


def _boxes():
    yield "square", _paint(0)
    yield "round", _paint(0, radii=(2,) * 4)
    yield "continuous", _paint(0, radii=SMOOTH)
    yield "mixed-curves", _paint(0, radii=(1, -2, 0, -3))
    yield "oversized-radius", _paint(0, radii=(10, 200, 0, 33))
    yield "soft-border", _paint(0, radii=CORNERS, params=(1.5, 1.125, 1))
    yield "opaque-border", _paint(0, radii=SMOOTH, params=(1, 0, 1), border=GREEN)
    yield "hidden-fill", _paint(0, radii=CORNERS, params=(0.75, 0, 0.5))
    yield "sides", _paint(0, radii=CORNERS, params=(2, 0, 1), uv=(0, 0.25, 1, 2))
    yield "collapsed-inner", _paint(0, radii=SMOOTH, params=(4, 0, 1), uv=(4, 1, 4, 2))
    yield "slant", _paint(0, uv=(0.375, 0, 0, -1))
    yield (
        "slant-border",
        _paint(0, radii=SMOOTH, params=(1, 0, 1), border=GREEN, uv=(-0.5, 0, 0, -1)),
    )
    yield "slant-clamped", _paint(0, uv=(4, 0, 0, -1))
    yield "border-band", _paint(0, radii=CORNERS, params=(1, 0, 1), uv=(1, -1, -5, 2))


def _shadows():
    yield "shadow", _paint(1, radii=CORNERS, params=(0, 1.25, 1))
    yield "shadow-minimum-sigma", _paint(1, radii=SMOOTH)
    yield (
        "shadow-hole",
        _paint(1, radii=(2, 0, 0, -1), params=(0, 0.875, 1), uv=(1.25, 1, 5, 3.25)),
    )
    yield "shadow-band", _paint(1, radii=CORNERS, params=(0, 1, 1), uv=(-1, 0, -3, 5))
    yield "inset-hard", _paint(3, params=(0.5, 0, 1), uv=(0.875, -0.75, 0, 0))
    yield "inset-square-subpixel", _paint(3, (2.25, 1.25, 0.5, 4.25), params=(1, 0, 1))
    yield (
        "inset-negative-spread",
        _paint(3, radii=SMOOTH, params=(-0.5, 1.25, 1), uv=(1.75, 0, 0, 0)),
    )
    yield "inset-collapsed", _paint(3, radii=CORNERS, params=(6, 0.5, 1))
    for suffix, sigma in (("below", 0.29999998), ("at", 0.3)):
        yield (
            "inset-threshold-" + suffix,
            _paint(3, radii=CORNERS, params=(0.5, sigma, 1), uv=(-0.25, 0.75, 0, 0)),
        )


def _clips():
    full = (-1, -1, 11, 10)
    bounds = (0.25, 0.75, 8.25, 7.875)
    for name, radii in [
        ("uniform", (2.35,) * 4),
        ("uniform-continuous", (-2.35,) * 4),
        ("mixed", (0.25, 1.125, 2.75, 8)),
        ("mixed-continuous", SMOOTH),
    ]:
        yield "clip-" + name, _paint(0, full, clip=bounds, clip_radii=radii)
    # The distant top-right radius forces a 2-pixel step at the visible corner.
    yield (
        "clip-coarse",
        _paint(0, full, clip=(0, 0, 160, 180), clip_radii=(5, 72, 32, 0)),
    )
    yield (
        "clip-coarse-continuous",
        _paint(0, full, clip=(0, 0, 800, 800), clip_radii=(-5, -400, -32, 0)),
    )
    yield "fade-linear", _paint(0, full, clip=bounds, fade=(-3, -2, -4, -1.5))
    yield "fade-smooth", _paint(0, full, clip=bounds, fade=(3, 2, 4, 1.5))
    yield "fade-half", _paint(0, full, fade=(1.23456, -2.1234, 2**-24, -(2**-23)))
    yield (
        "fade-inward",
        _paint(
            0,
            full,
            clip=bounds,
            fade=(-3, 2, -4, 1.5),
            fade_origin=(-2, 0.25, 12.5, 8),
            clip_radii=CORNERS,
        ),
    )
    yield (
        "fade-outer",
        _paint(0, full, clip=bounds, fade=(1, -2, 3, -1), fade_origin=(1, -2, 8, 12)),
    )
    yield (
        "fade-saturated",
        _paint(0, full, fade=(70000, -90000, 0, 0), fade_origin=(-75000, -45000, 9, 8)),
    )


def _strokes():
    for name, width, cap in (
        ("butt", 0.875, 0),
        ("round", 0.875, 1),
        ("thin", 0.125, 1),
    ):
        yield "stroke-" + name, _paint(5, CANVAS, radii=LINE, params=(width, cap, 1))
    yield "stroke-point", _paint(5, CANVAS, radii=(4, 3, 4, 3), params=(1.25, 1, 1))
    yield "stroke-empty-butt", _paint(5, CANVAS, radii=(4, 3, 4, 3), params=(1, 0, 1))
    for name, radii, phase in (
        ("square", ZERO, 0),
        ("mixed", CORNERS, -1.5),
        ("continuous", SMOOTH, 3.5),
        ("round", (3,) * 4, 0.4),
    ):
        yield (
            "dashes-" + name,
            _paint(10, radii=radii, params=(1.25, 0.75, 1), uv=(2, 1.5, phase, 0)),
        )
    for name, width, uv in [
        ("dots", 0.625, (2.25, 1, -1.125, 1)),
        ("dashes", 1.25, (3, 1.75, -0.5, 2)),
        ("solid", 0.75, (1.75, 2, 1, 2)),
        ("wave", 1.25, (4, 1.375, 0.125, 3)),
        ("tight", 0.625, (1.125, 0.375, -1.875, 3)),
    ]:
        yield "decoration-" + name, _paint(10, params=(width, 0, 1), uv=uv)
    yield (
        "triangle-clipped",
        _paint(
            6,
            CANVAS,
            radii=(1, 0, 8.5, 6),
            uv=(0, 7, 0, 0),
            params=(7, 0, 1),
            clip_radii=CORNERS,
            fade=(2, 0, -4, 0),
        ),
    )


def _gradients():
    yield "vertical", _paint(4, radii=CORNERS, uv=GREEN)
    yield "vertical-border", _paint(4, radii=SMOOTH, params=(1.5, 0, 1), uv=GREEN)
    yield "vertical-subpixel", _paint(4, (1, 2.375, 7, 0.625), uv=RED)
    yield "angled", _paint(11, uv=(0.0625, -0.125, 0, 0))
    yield "angled-slant", _paint(11, radii=SMOOTH, uv=(-0.1, 0.1, 0, -0.25))
    yield "radial", _paint(11, radii=CORNERS, uv=(4.5, 2, 3, 2))
    yield "radial-open", _paint(11, params=(2.25, 0, 2.75), uv=(3, 2.75, 4, 3))
    for suffix, stops in (
        ("equal", (0.5, 0, 0.5)),
        ("reversed", (0.625, 0, 0.375)),
        ("close", (0.5, 0, 0.5000005)),
    ):
        yield "hard-stop-" + suffix, _paint(11, params=stops, uv=(0.125, 0, 0, 0))


def _glyphs():
    for name, turn, exponent, uv in [
        ("nearest", 0, 1, ZERO),
        ("atlas-edge", 0, 1, (3, 2, 0, 0)),
        ("bilinear", 0, 1, (0, 0, 4, 3)),
        ("square", 0, 2, ZERO),
        ("sqrt", 0, 0.5, ZERO),
        ("fractional", 0, 0.725, (1, 1, 3, 3)),
        ("quarter", math.pi / 2, 1.125, ZERO),
        ("negative", -0.625, 1.71, (0, 0, 5, 5)),
        ("rotated", 0.3125, 0.6, (1, 0, 3, 5)),
        ("full-turn", math.tau, 3.25, ZERO),
        ("extreme-turn", -999999, 0.3125, (0, 0, 4, 4)),
        ("large-exponent", 0, 1e6, ZERO),
    ]:
        yield (
            "glyph-" + name,
            _paint(
                2,
                (0.5, 1, 5, 4),
                params=(turn, 0, exponent),
                uv=uv,
                clip=(0.25, 0.5, 5.75, 5.5),
            ),
        )


def scenes():
    for group in (_boxes, _shadows, _clips, _strokes, _gradients):
        for name, item in group():
            yield name, _scene(item)
    for name, item in _glyphs():
        yield name, _scene(item, size=(6, 6))

    yield "clear", _scene(clear=INK)
    yield (
        "tiny-dashes",
        _scene(_paint(10, params=(1, 0, 1), uv=(1e-38, 1e-38, 0, 0)), clear=INK),
    )
    # The CPU renderer ignores effect marks. Its pixel inspector reports
    # an unsupported shader if the query intersects the effect's bounds.
    marker = _paint(12, (12, 9, 1, 1), border=(65535, 12345, 0, 0))
    yield "effect-slot", _scene(marker, clear=RED)
    yield "effect-on-canvas", _scene(dict(marker, rect=list(CANVAS)), clear=BLUE)

    axis = (0.125, 0, 0, 0)
    # The middle column samples exactly t = 0.5. Only the second band owns it.
    low = _paint(11, params=(0, 0, 2.5), uv=axis, border=GREEN)
    high = _paint(11, params=(2.5, 0, 1), uv=axis, fill=GREEN)
    yield "open-stop-pair", _scene(low, high)
    yield "open-stop-reversed", _scene(high, low)

    shadow = _paint(1, radii=CORNERS, params=(0, 0.875, 1), fill=RED)
    card = _paint(0, radii=CORNERS, params=(0.5, 0, 1), border=GREEN)
    inset = _paint(3, radii=CORNERS, params=(0.375, 0.65, 1), fill=INK, uv=(0, 1, 0, 0))
    text = _paint(
        2, (2, 1.5, 5, 5), params=(-0.375, 0, 0.85), uv=(0, 0, 5, 5), fill=GREEN
    )
    yield "raised-card", _scene(shadow, card, inset, text, clear=INK)
    line = _paint(5, CANVAS, radii=LINE, params=(0.375, 1, 1), fill=RED)
    triangle = _paint(6, CANVAS, radii=(0, 0, 9, 0), uv=(3, 7, 0, 0), params=(7, 0, 1))
    wave = _paint(10, params=(0.875, 0, 1), uv=(3, 0.875, 0, 3), fill=GREEN)
    tint = _paint(4, radii=SMOOTH, uv=RED)
    yield "stack", _scene(tint, triangle, line, wave, clear=BLUE)
    yield "stack-reversed", _scene(wave, line, triangle, tint, clear=BLUE)
    yield (
        "all-kinds",
        _scene(
            shadow,
            card,
            inset,
            marker,
            low,
            tint,
            text,
            line,
            triangle,
            wave,
            clear=INK,
        ),
    )

    yield from layers()
    yield from transforms()


def layers():
    def group(alpha=1, plus=0, clip=CANVAS, **extra):
        return _paint(
            8,
            ZERO,
            params=(plus, 0, 0),
            fill=(0, 0, 0, alpha),
            border=ZERO,
            clip=clip,
            **extra,
        )

    end = _paint(9, ZERO, params=(0, 0, 0), fill=ZERO, border=ZERO)
    blue = _paint(0, (0.5, 0, 7.25, 6.375), radii=CORNERS, fill=BLUE)
    red = _paint(0, (1.5, 1.5, 6.75, 5.25), radii=SMOOTH, fill=RED)
    tint = _paint(4, radii=SMOOTH, uv=RED)
    halves = group(0.5)
    plus = group(0.875, 1)
    clip = group(clip=(2, 1, 6, 7))
    hole = group(0.8, radii=(3.5, 3.5, 1, 3))
    cached = _paint(
        8,
        (1.25, 2, 5, 4),
        params=(0, 0, 1),
        fill=(0, 0, 0, 1),
        border=ZERO,
        radii=(13, 25, 17, 123),
        uv=(4, 0, 0, 0),
    )
    for name, scope in [
        ("scissor", clip),
        ("opacity", halves),
        ("hidden", group(0)),
        ("additive", plus),
        ("hole", hole),
        ("cache", cached),
        ("round", group(clip_radii=CORNERS)),
        ("fractional", group(clip=(0.125, 1.625, 6.75, 6.125))),
        ("fade", group(fade=(2, -3, 3, 1))),
        ("negative-zero", group(fade=(-0.0, 0, 0, 0))),
        ("tiny-fade", group(fade=(1e-9, 0, 0, 0))),
    ]:
        yield "layer-" + name, _scene(scope, blue, red, blue, end, clear=INK)
    yield "layer-empty", _scene(halves, end, red, clear=INK)
    yield (
        "layer-stack",
        _scene(
            tint, clip, blue, halves, red, plus, blue, red, end, end, end, clear=GREEN
        ),
    )
    yield (
        "layer-reuse",
        _scene(halves, tint, end, halves, blue, red, end, plus, red, red, end),
    )
    yield (
        "layer-nested-add",
        _scene(plus, tint, group(), red, blue, end, blue, end, clear=INK),
    )
    yield (
        "layer-nested-clip",
        _scene(halves, tint, clip, red, blue, end, end, clear=INK),
    )
    yield "layer-limit", _scene(*([group(0.9375)] * 16), red, blue, *([end] * 16))


def strips():
    # 257 wide gives 255 rows per strip. Cross both joins and put
    # different colors on opposite sides to expose stale scratch pixels.
    canvas = (0, 0, 257, 516)
    a = _paint(
        8, ZERO, params=(0, 0, 0), fill=(0, 0, 0, 0.875), border=ZERO, clip=canvas
    )
    b = _paint(
        8, ZERO, params=(1, 0, 0), fill=(0, 0, 0, 0.75), border=ZERO, clip=canvas
    )
    end = _paint(9, ZERO, params=(0, 0, 0), fill=ZERO, border=ZERO, clip=canvas)
    top = _paint(0, (0, 250, 257, 13), fill=BLUE, clip=canvas)
    low = _paint(0, (1, 505, 255, 11), fill=GREEN, clip=canvas)
    mid = _paint(0, (61.5, 254.75, 128, 257), fill=RED, clip=canvas)
    return _scene(
        a, top, b, mid, mid, low, end, end, a, low, end, top, size=canvas[2:], clear=INK
    )


def transforms():
    """Compare transformed layer composites with Rune's complete frame."""

    def turn(angle, pivot=(4.25, 3.5), *, alpha=1, plus=0, **extra):
        return _paint(
            8,
            ZERO,
            params=(plus, 0, 0),
            fill=(0, 0, 0, alpha),
            border=ZERO,
            turn=(angle, *pivot),
            **extra,
        )

    def affine(matrix, offset=(0, 0), *, alpha=1, plus=0, **extra):
        return _paint(
            8,
            ZERO,
            params=(plus, 0, 3),
            fill=(0, 0, 0, alpha),
            border=matrix,
            uv=(*offset, 0, 0),
            **extra,
        )

    def project(matrix, *, alpha=1, plus=0, **extra):
        a, b, tx, c, d, ty, g, h, i = matrix
        return _paint(
            8,
            ZERO,
            params=(plus, 0, 5),
            fill=(g, h, i, alpha),
            border=(a, b, c, d),
            uv=(tx, ty, 0, 0),
            **extra,
        )

    end = _paint(9, ZERO, params=(0, 0, 0), fill=ZERO, border=ZERO)
    wide = (-16, -16, 24, 24)
    blue = _paint(0, (0.25, 0.875, 6.5, 3.75), radii=CORNERS, clip=wide)
    red = _paint(0, (3.625, 2.25, 3.5, 5.125), radii=SMOOTH, fill=RED, clip=wide)
    origin = _paint(0, (-2.5, -1.375, 4.75, 3.5), fill=GREEN, clip=wide)
    rotated = turn(-0.53125)
    pivot = (4.5, 4)
    plus = turn(0.375, plus=1, alpha=0.75)
    slant = affine((1, 0.375, -0.25, 0.875), (-0.5, 1.625))
    tilt = project((1.25, 0, 0.25, 0.125, 1.125, -0.5, 0.0625, -0.03125, 1))
    for name, scope in [
        ("turn-quarter", turn(math.pi / 2, pivot)),
        ("turn-negative", rotated),
        ("turn-half", turn(math.pi, pivot)),
        ("turn-remote-pivot", turn(0.25, (-2.75, 1))),
        (
            "turn-fractional-clip",
            turn(0.625, alpha=0.6875, clip=(1.125, 0.5, 7.75, 6.25)),
        ),
        ("turn-fade", turn(-0.25, fade=(2, -1, 3, 0), clip_radii=SMOOTH)),
        ("turn-hole", turn(0.875, radii=(4, 3, 0.75, 2.5))),
        ("affine-identity", affine((1, 0, 0, 1))),
        ("affine-subpixel", affine((1, 0, 0, 1), (0.5, -0.25))),
        ("affine-reflect", affine((-1, 0, 0, 1), (9, 0))),
        ("affine-axis-swap", affine((0, 1, 1, 0))),
        ("affine-shrink", affine((0.5, 0, 0, 0.375), (3, 1))),
        ("affine-shear", slant),
        ("affine-magnify", affine((1.875, -0.125, 0.25, 1.25), (-1.5, -2.25))),
        ("affine-clipped", affine((0.875, 0, -0.25, 1), (0, 1), clip_radii=CORNERS)),
        ("affine-singular", affine((1, 2, 0.5, 1))),
        ("project-tilt", tilt),
        ("project-shear", project((1, 0.375, -0.5, -0.25, 0.875, 1.625, 0, 0, 1))),
        ("project-reflect", project((-1, 0, 8, 0, 1, 0, -0.03125, 0.0625, 1))),
        (
            "project-fade",
            project(
                (1, 0, 1, 0, 1, 1, 0.125, 0.0625, 1),
                alpha=0.625,
                fade=(2, 1.5, 2, -3),
                clip_radii=CORNERS,
            ),
        ),
        ("project-singular", project((1, 1, 0, 1, 1, 0, 0.125, 0, 1))),
        ("project-behind", project((-1, 0, 0, 0, -1, 0, 0, 0, -1))),
        # The source straddles w=0. Its projected bounds require polygon clipping.
        ("project-horizon", project((1, 0, 0, 0, 1, 0, -0.25, 0, 1))),
        ("project-corner", project((0.5, 0, 0, 0, 0.5, 0, -0.078125, -0.078125, 1))),
        ("project-inverse-horizon", project((1, 0, 0, 0, 1, 0, 0.25, 0, 1))),
    ]:
        yield "layer-" + name, _scene(scope, blue, red, end, clear=INK)

    # A tiny affine still samples the origin at the central pixel. A scaled
    # identity homography projects all source points to their original positions.
    for name, scale in (("below", 0.99e-6), ("above", 1.01e-6)):
        scope = affine((scale, 0, 0, scale), (4.5, 3.5))
        yield "layer-affine-cutoff-" + name, _scene(scope, origin, end)
    for name, scale in (("below", 0.99e-4), ("above", 1.01e-4)):
        scope = project((scale, 0, 0, 0, scale, 0, 0, 0, scale))
        yield "layer-project-cutoff-" + name, _scene(scope, blue, red, end)

    rounded = _paint(8, ZERO, params=(0, 0, 0), fill=(0, 0, 0, 1), border=CORNERS)
    yield "layer-legacy-radii", _scene(rounded, blue, red, end, clear=INK)
    yield (
        "layer-turn-radii",
        _scene(
            dict(rounded, turn=[0.25, 4, 3], uv=[-1, 0, 55, 0]),
            blue,
            red,
            end,
            clear=INK,
        ),
    )
    yield (
        "layer-turn-depth",
        _scene(
            *([rotated, slant, tilt, rounded] * 4), blue, red, *([end] * 16), clear=INK
        ),
    )
    yield "layer-turn-plus", _scene(plus, blue, red, blue, end, clear=INK)
    yield (
        "layer-affine-plus",
        _scene(affine((1, 0, 0, 1), (0.5, 0.5), plus=1), red, red, blue, end),
    )
    yield (
        "layer-project-plus",
        _scene(project((1, 0, 1, 0, 1, 0, 0.0625, 0, 1), plus=1), blue, blue, red, end),
    )
    yield "layer-negative-source", _scene(affine((1, 0, 0, 1), (4, 3)), origin, end)
    yield "layer-turn-negative-source", _scene(turn(math.pi / 2, (0, 3)), origin, end)
    glyph = _paint(
        2, (-1.625, -1.25, 4, 6), params=(0.375, 0, 0.75), uv=(0, 0, 5, 5), clip=wide
    )
    yield "layer-turn-glyph", _scene(turn(-0.6875, (4.5, 0)), glyph, end, clear=RED)

    # Rune stores a turn and a cache on separate openers.
    cache = _paint(
        8,
        (1.25, 0.75, 4.5, 5),
        params=(0, 0, 1),
        fill=(0, 0, 0, 1),
        border=ZERO,
        radii=(13, 5, 2, 40),
        uv=(123, 0, 0, 0),
    )
    scissor = _paint(
        8, ZERO, params=(0, 0, 0), fill=(0, 0, 0, 1), border=ZERO, clip=(1, 1, 6, 6)
    )
    yield "layer-turn-cached", _scene(rotated, cache, blue, red, end, end)
    yield "layer-cached-turn", _scene(cache, rotated, blue, red, end, end)
    yield "layer-scissor-turn", _scene(scissor, plus, blue, red, end, end)
    yield "layer-turn-scissor", _scene(plus, scissor, blue, red, end, end)
    yield "layer-turn-nested", _scene(rotated, blue, turn(1.25, (4, 5)), red, end, end)
    yield (
        "layer-project-affine-turn",
        _scene(tilt, red, slant, blue, plus, red, blue, end, end, end),
    )
    yield (
        "layer-turn-reuse",
        _scene(tilt, blue, end, rotated, red, end, slant, origin, end),
    )

    # A 257-pixel row leaves 255 whole rows in the original strip buffer.
    # Both sides of the boundary sample texels from the other side.
    canvas = (0, 0, 257, 268)
    scope = turn(0.1875, (128, 255), clip=canvas)
    top = _paint(0, (70, 249, 118, 6), clip=canvas)
    bottom = _paint(0, (70, 255, 118, 6), fill=RED, clip=canvas)
    yield (
        "layer-turn-strips",
        _scene(scope, top, bottom, end, size=canvas[2:], clear=INK),
    )
