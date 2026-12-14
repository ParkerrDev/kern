"""Independent pixel oracles for interleaved Paint pages, Rune 6310d14246e7."""

import json
from pathlib import Path

from .backdrop_cases import cases as backdrops
from .blur_cases import cases as blurs
from .image_cases import NEAREST, TINT
from .image_cases import cases as images
from .scenes import ZERO, _paint, _scene
from .scenes import scenes as layers

# Place each slot against the bottom right corner, with transparent guards
# to its left and above. Its final pixel is the final pixel of its page.
MARGINS = ((2, 0), (0, 3), (6, 1), (1, 4))
RED, GREEN, BLUE, WHITE = (
    bytes.fromhex(v) for v in ("ff0000ff", "00ff00ff", "0000ffff", "ffffffff")
)


def _page(index, data, w=1, h=1):
    left, top = MARGINS[index]
    width, height = w + left, h + top
    pixels = bytearray(4 * width * height)
    for y in range(h):
        start = 4 * ((y + top) * width + left)
        pixels[start : start + 4 * w] = data[4 * w * y : 4 * w * (y + 1)]
    return {"width": width, "height": height, "data": list(pixels)}


def _draw(item, index, flags, mode, w=1, h=1):
    return dict(item, params=(index, 7, flags, mode), uv=(*MARGINS[index], w, h))


def _extract(source, item, index):
    x, y, w, h = item["uv"]
    flags, mode = item["params"][2:]
    data = bytearray()
    for row in range(y, y + h):
        offset = 4 * (row * source["width"] + x)
        data.extend(source["data"][offset : offset + 4 * w])
    return _page(index, data, w, h), _draw(item, index, flags, mode, w, h)


def _relocate(frame):
    pages, draws = [], []
    for index, item in enumerate(frame["primitives"]):
        page, draw = _extract(frame["images"], item, index)
        pages.append(page)
        draws.append(draw)
    result = dict(frame, pages=pages, primitives=draws)
    del result["images"]
    return result


def _panels(corpus):
    # Place independent tiled draws side by side on shuffled pages. Integer
    # translations keep the original texel centers and edge coverage exact.
    pages, draws, panels = [], [], []
    for i, name in enumerate(("mirror", "repeat", "extend", "repeat-nearest")):
        frame, pixels = corpus["image-" + name]
        (item,) = frame["primitives"]
        w, h = frame["width"], frame["height"]
        x, y, tw, th = item["border"]
        left = i * w
        rect = (left, 0, w, h)
        clip = (left, 0, left + w, h)
        panels.append(pixels)
        page, draw = _extract(frame["images"], item, i)
        pages.append(page)
        draws.append(
            dict(
                draw,
                rect=rect,
                clip=clip,
                border=(x + left, y, tw, th),
            )
        )
    frame = _scene(*(draws[i] for i in (2, 0, 3, 1)), size=(w * len(draws), h))
    frame["pages"] = pages
    return frame, b"".join(
        panel[start : start + 4 * w]
        for start in range(0, 4 * w * h, 4 * w)
        for panel in panels
    )


def _tinted(frame):
    # A tinted opaque texel has the same coverage and color as a solid box.
    pages = [_page(i, color) for i, color in enumerate((RED, GREEN, BLUE, WHITE))]
    order = iter((3, 1, 0, 2))
    draws = [
        _draw(item, next(order), TINT, 1) if item["params"][1] == 0 else item
        for item in frame["primitives"]
    ]
    return dict(frame, pages=pages, primitives=draws)


def _masks():
    # All image slots have identical UVs. Only the page index changes color.
    rect = (0, 0, 4, 2)
    red = _paint(7, rect, fill=(0, 0, 0, 1), params=(0, NEAREST, 0), uv=(0, 0, 1, 1))
    blue = dict(red, params=(1, 7, NEAREST, 0), clip=(2, 0, 4, 2))
    hidden = _paint(8, ZERO, fill=ZERO, border=ZERO, params=ZERO[:3])
    white = dict(red, params=(2, 7, NEAREST, 0))
    end = _paint(9, ZERO, fill=ZERO, border=ZERO, params=ZERO[:3])
    glyph = _paint(2, rect, fill=(0, 1, 0, 1))
    frame = _scene(red, glyph, hidden, white, end, blue, size=(4, 2))
    frame["atlas"] = {"width": 4, "height": 2, "data": [0, 255, 255, 0, 255, 0, 0, 255]}
    frame["pages"] = [
        {"width": 1, "height": 1, "data": list(c)} for c in (RED, BLUE, WHITE)
    ]
    return frame, RED + GREEN + BLUE + BLUE + GREEN + RED + BLUE + BLUE


def _strips():
    # A 257-pixel row makes the strip joins fall at y=255 and y=510.
    canvas = (0, 0, 257, 511)
    opaque = (0, 0, 0, 1)
    layer = _paint(8, ZERO, fill=opaque, border=ZERO, params=ZERO[:3], clip=canvas)
    end = _paint(9, ZERO, fill=ZERO, border=ZERO, params=ZERO[:3], clip=canvas)
    colors = RED, GREEN, BLUE, WHITE
    pages = [_page(i, color) for i, color in enumerate(colors)]
    draws = []
    for i, y, rows in ((3, 0, 511), (0, 254, 3), (2, 508, 3), (1, 255, 1), (0, 510, 1)):
        item = _paint(7, (0, y, 257, rows), fill=opaque, clip=canvas)
        draws.append(_draw(item, i, NEAREST, 0))
    frame = _scene(layer, *draws, end, size=canvas[2:])
    frame["pages"] = pages
    rows = WHITE * 254 + RED + GREEN + RED + WHITE * 251 + BLUE * 2 + RED
    return frame, b"".join(rows[i : i + 4] * 257 for i in range(0, len(rows), 4))


def scenes():
    corpus = images()
    yield "page-panels", *_panels(corpus)
    frame, expected = corpus["image-multi"]
    yield "page-overlap", _relocate(frame), expected
    captures = json.loads(Path(__file__).with_name("frames.json").read_bytes())["cases"]
    frames = dict(layers())
    for name in ("layer-hidden", "layer-nested-add", "layer-project-affine-turn"):
        yield (
            "page-" + name,
            _tinted(frames[name]),
            bytes.fromhex(captures[name]["rgba"]),
        )
    for group, names in (
        (blurs(), ("blur-reduced-plus",)),
        (backdrops(), ("backdrop-swap", "backdrop-contrast", "backdrop-twice")),
    ):
        for name in names:
            frame, expected = group[name]
            yield "page-" + name, _tinted(frame), expected
    yield "page-masks", *_masks()
    yield "page-strips", *_strips()
