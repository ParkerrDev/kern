"""Binary64 reference for Rune image draws on a linear-blending sRGB target.

The atlas is deliberately asymmetric, with a guard color around the default
slot. Form the full two-dimensional filter footprint before sampling. Convert
each source texel to premultiplied linear color before combining weights.
See rune/LICENSE and Rune's shader.wgsl and clip.wgsl at 6310d14246e7.
"""

from math import atan2, floor, fsum, hypot, pi, prod

from .scenes import ZERO, _paint, _scene

PREMUL, TINT, NEAREST, P3, LINEAR, BT2020, INVERT, OPAQUE = (1 << i for i in range(8))
GAMUT = {
    P3: (
        (1.2249402, -0.22494018, 0),
        (-0.042056955, 1.042057, 0),
        (-0.019637555, -0.07863605, 1.0982736),
    ),
    BT2020: (
        (1.660491, -0.5876411, -0.07284986),
        (-0.12455048, 1.1328999, -0.008349422),
        (-0.018150764, -0.1005789, 1.1187297),
    ),
}
TEXELS = (
    (249, 2, 77, 255),
    (21, 193, 48, 152),
    (17, 0, 251, 0),
    (29, 84, 218, 92),
    (1, 69, 177, 43),
    (215, 172, 109, 238),
    (71, 189, 32, 189),
    (96, 8, 91, 255),
    (177, 195, 31, 117),
    (21, 127, 245, 71),
    (244, 137, 214, 221),
    (7, 11, 10, 255),
)


def _unit(x):
    return max(0, min(1, x))


def _linear(x):
    return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4


def _srgb(x):
    return x * 12.92 if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055


def _store(rgba):
    return bytes(
        floor(255 * _unit(_srgb(v) if k < 3 else v) + 0.5) for k, v in enumerate(rgba)
    )


def _atlas(flags):
    data = [254, 3, 246, 255] * 30
    for i, (*rgb, alpha) in enumerate(TEXELS):
        at = 4 * ((i // 4 + 1) * 6 + i % 4 + 1)
        if flags & OPAQUE:
            alpha = 255
        if flags & PREMUL:
            if flags & LINEAR:
                rgb = [round(v * alpha / 255) for v in rgb]
            else:
                rgb = [round(255 * _srgb(_linear(v / 255) * alpha / 255)) for v in rgb]
        data[at : at + 4] = *rgb, alpha
    return {"width": 6, "height": 5, "data": data}


def _axis(coord, size, mode, nearest):
    if nearest:
        samples = [(floor(coord), 1)]
    else:
        i, t = divmod(coord - 0.5, 1)
        samples = [(int(i), 1 - t), (int(i) + 1, t)]
    for index, weight in samples:
        if mode == 4:
            # Reflect about the edge between texels at every odd tile.
            tile, index = divmod(index, size)
            if tile % 2:
                index = size - 1 - index
        elif mode == 3:
            index %= size
        else:
            index = max(0, min(index, size - 1))
        yield index, weight


def _texel(atlas, x, y, flags):
    start = 4 * (y * atlas["width"] + x)
    *rgb, alpha = [v / 255 for v in atlas["data"][start : start + 4]]
    if not flags & LINEAR:
        rgb = list(map(_linear, rgb))
    if not flags & PREMUL:
        rgb = [v * alpha for v in rgb]
    return *rgb, alpha


def _sample(atlas, item, x, y):
    _, _, flags, mode = item["params"]
    left, top, w, h = item["border" if mode >= 2 else "rect"]
    ox, oy, sw, sh = item["uv"]
    xs = list(_axis((x - left) * sw / w, sw, mode, flags & NEAREST))
    ys = list(_axis((y - top) * sh / h, sh, mode, flags & NEAREST))
    taps = [
        (wx * wy, _texel(atlas, ox + a, oy + b, flags)) for a, wx in xs for b, wy in ys
    ]
    *rgb, alpha = [fsum(weight * t[k] for weight, t in taps) for k in range(4)]
    if flags & TINT:
        return [v * alpha for v in item["fill"]]
    if flags & (BT2020 | P3):
        matrix = GAMUT[BT2020 if flags & BT2020 else P3]
        rgb = [fsum(a * b for a, b in zip(row, rgb, strict=True)) for row in matrix]
    if flags & INVERT and alpha:
        rgb = [alpha * _linear(1 - _srgb(_unit(v / alpha))) for v in rgb]
    return [v * item["fill"][3] for v in (*rgb, alpha)]


def _coverage(item, x, y):
    left, top, w, h = item["rect"]
    u, v = x - left, y - top
    tl, tr, br, bl = item["radii"]
    r = (tl if u <= w / 2 else tr) if v <= h / 2 else (bl if u <= w / 2 else br)
    dx, dy = min(u, w - u), min(v, h - v)
    radius = min(abs(r), w / 2, h / 2)
    reach = radius if r >= 0 else radius * 1.52866483
    dist = min(dx, dy)
    if dx < reach and dy < reach:
        a, b = reach - dx, reach - dy
        if r < 0:
            t = (4 * atan2(b, a) / pi - 1) ** 2
            reach *= 1.14602295 - 0.37573161 * t + 0.30796609 * t**2 - 0.07724354 * t**3
        dist = reach - hypot(a, b)
    l, t, right, bottom = item["clip"]
    return _unit(dist + 0.5) * prod(
        _unit(d + 0.5) for d in (x - l, y - t, right - x, bottom - y)
    )


def _pixel(scene, x, y):
    dest = _store(scene["clear"])
    for item in scene["primitives"]:
        cov = _coverage(item, x, y)
        if cov:
            src = _sample(scene["images"], item, x, y)
            back = [*(_linear(c / 255) for c in dest[:3]), dest[3] / 255]
            dest = _store(
                cov * a + (1 - cov * src[3]) * b for a, b in zip(src, back, strict=True)
            )
    return dest


def _case(
    flags=0,
    mode=1,
    *,
    size=(11, 9),
    slot=(1, 1, 4, 3),
    tile=(4.25, 3.75, 5, 4),
    rect=None,
    radii=ZERO,
    clip=None,
    fill=(0, 0, 0, 211 / 256),
    clear=ZERO,
    second=None,
):
    canvas = (0, 0, *size)
    item = _paint(
        7,
        rect or canvas,
        radii=radii,
        params=(0, flags, mode),
        border=tile if mode >= 2 else ZERO,
        uv=slot,
        fill=fill,
        clip=clip or canvas,
    )
    scene = _scene(item, size=size, clear=clear)
    scene["images"] = _atlas(flags)
    if second is not None:
        scene["primitives"].append(dict(item, node=2, source="paint", **second))
    pixels = b"".join(
        _pixel(scene, x + 0.5, y + 0.5) for y in range(size[1]) for x in range(size[0])
    )
    return scene, pixels


def cases():
    color = (0.0625, 0.4375, 0.1875, 197 / 256)
    return {
        "image-nearest": _case(NEAREST, 0, size=(4, 3), fill=(0, 0, 0, 1)),
        "image-downsample": _case(size=(3, 2)),
        "image-bilinear": _case(),
        "image-premul": _case(PREMUL),
        "image-premul-nearest": _case(PREMUL | NEAREST),
        "image-linear": _case(LINEAR),
        "image-linear-premul": _case(LINEAR | PREMUL),
        "image-opaque": _case(OPAQUE, fill=(0, 0, 0, 1)),
        "image-p3": _case(P3),
        "image-bt2020": _case(BT2020),
        "image-p3-invert": _case(P3 | INVERT | NEAREST),
        "image-invert": _case(INVERT),
        "image-invert-linear": _case(LINEAR | INVERT),
        "image-tint": _case(TINT, fill=color),
        "image-tint-ignore-invert": _case(TINT | INVERT | P3, fill=color),
        "image-opacity": _case(fill=color, clear=(0.125, 0.25, 0.03125, 0.6875)),
        "image-rounded": _case(radii=(1, 2, 3, 4), rect=(0.25, 1, 9.5, 7.75)),
        "image-continuous": _case(radii=(-2, -3, -4, -1)),
        "image-clipped": _case(clip=(2.25, 1, 9.75, 7.125), rect=(-1, -2, 14, 12)),
        "image-one-texel": _case(PREMUL, 3, slot=(2, 2, 1, 1)),
        "image-last-texel": _case(NEAREST, slot=(5, 4, 1, 1), size=(1, 1)),
        "image-extend": _case(0, 2),
        "image-extend-nearest": _case(NEAREST, 2),
        "image-repeat": _case(0, 3),
        "image-repeat-nearest": _case(NEAREST, 3),
        "image-mirror": _case(PREMUL, 4),
        "image-mirror-nearest": _case(NEAREST, 4),
        "image-multi": _case(
            second={
                "rect": (2, 1, 7, 5),
                "params": (0, 7, LINEAR, 1),
                "uv": (2, 1, 2, 2),
                "fill": color,
            }
        ),
    }
