"""Independent RGBA8 expectations for axis-aligned blurred Rune layers.

Each input is a constant premultiplied color times the outer product of two
interval masks. Box reduction, Gaussian convolution, linear reconstruction
and rectangular clipping all preserve this factorization. Compute the two
axes separately in binary64, with unpaired taps and integer overlap lengths.
Quantize only once, on the transparent root surface.
"""

from math import ceil, exp, fsum, sqrt

from .scenes import ZERO, _paint, _scene


def _filter(line, sigma):
    n = len(line)
    m = ceil(n / min(8, max(1, sigma / 3)))
    scale = n / m
    # Each output bin is n units wide and each source pixel is m units wide.
    reduced = []
    for i in range(m):
        a, b = i * n, (i + 1) * n
        reduced.append(
            fsum(
                line[j] * (min(b, (j + 1) * m) - max(a, j * m))
                for j in range(a // m, (b + m - 1) // m)
            )
            / n
        )

    width = sqrt(sigma**2 - (scale**2 - 1) / 4) / scale
    radius = ceil(3 * width)
    weights = [exp(-0.5 * (d / width) ** 2) for d in range(radius + 1)]
    norm = weights[0] + 2 * fsum(weights[1:])
    filtered = [
        fsum(
            reduced[j] * weights[abs(j - i)]
            for j in range(max(0, i - radius), min(m, i + radius + 1))
        )
        / norm
        for i in range(m)
    ]

    # Reconstruct at output pixel centers with a transparent border.
    padded = [0, *filtered, 0]
    result = []
    for x in range(n):
        j, frac = divmod((2 * x + 1) * m - n, 2 * n)
        result.append(((2 * n - frac) * padded[j + 1] + frac * padded[j + 2]) / (2 * n))
    return result


def _axis(start, length, lo, hi, sigmas):
    values = dict.fromkeys(range(start, start + length), 1)
    for requested in reversed(sigmas):
        sigma = min(64, max(0.001, requested))
        pad = ceil(3 * sigma)
        line = [values.get(i, 0) for i in range(lo - pad, hi + pad)]
        blurred = _filter(line, sigma)
        values = dict(zip(range(lo, hi), blurred[pad:-pad], strict=True))
    return values


def _encode(value, alpha):
    if not alpha:
        value = (
            12.92 * value if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055
        )
    return min(255, int(255 * value + 0.5))


def _case(size, rect, *sigmas, clip=None, plus=False, opacity=1):
    w, h = size
    canvas = (0, 0, w, h)
    clip = clip or canvas
    layers = [
        _paint(
            8,
            canvas,
            fill=(0, 0, 0, opacity if i == 0 else 1),
            border=ZERO,
            params=(int(plus), sigma, 0),
            clip=clip,
        )
        for i, sigma in enumerate(sigmas)
    ]
    end = _paint(9, ZERO, params=(0, 0, 0), fill=ZERO, border=ZERO, clip=canvas)
    color = (0.75, 0.1875, 0.03125, 0.875)
    box = _paint(0, rect, fill=color, border=ZERO, clip=(-1024, -1024, 1024, 1024))
    boxes = [box]
    if plus:
        # Saturate before filtering. Two identical boxes overflow red and alpha.
        boxes.append(box)
        color = tuple(min(1, 2 * c) for c in color)
    scene = _scene(*layers, *boxes, *([end] * len(layers)), size=size)
    xs = _axis(rect[0], rect[2], clip[0], clip[2], sigmas)
    ys = _axis(rect[1], rect[3], clip[1], clip[3], sigmas)
    pixels = bytes(
        _encode(opacity * c * xs.get(x, 0) * ys.get(y, 0), k == 3)
        for y in range(h)
        for x in range(w)
        for k, c in enumerate(color)
    )
    return scene, pixels


def cases():
    return {
        "blur-subpixel": _case((5, 3), (2, 1, 1, 1), 0.125),
        "blur-impulse": _case((13, 11), (5, 6, 1, 1), 1.25),
        "blur-outside": _case((11, 9), (-3, 1, 3, 6), 1.5),
        "blur-clip": _case((19, 12), (2, 0, 14, 8), 2, clip=(4, 3, 15, 11)),
        "blur-plus": _case((14, 13), (4, 6, 6, 5), 1.75, plus=True),
        "blur-direct": _case((25, 19), (12, 3, 7, 15), 3, opacity=0.625),
        "blur-fractional": _case((31, 17), (0, 4, 15, 10), 4.25),
        "blur-even": _case((24, 20), (9, 1, 11, 9), 6),
        "blur-reduced-plus": _case((29, 15), (1, 3, 17, 9), 5.5, plus=True),
        "blur-column": _case((1, 23), (-2, 4, 6, 14), 4.125),
        "blur-nested": _case((21, 17), (12, 1, 10, 9), 2.5, 1.25),
        "blur-nested-reduced": _case((26, 23), (5, 8, 11, 19), 5.25, 1.75),
        "blur-wide": _case((41, 27), (4, 0, 20, 29), 25),
        "blur-clamped": _case((7, 5), (-18, -9, 29, 34), 80),
    }
