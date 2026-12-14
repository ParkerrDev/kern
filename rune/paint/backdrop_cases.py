"""Small independent linear-light backdrop scenes, Rune 6310d14246e7.

Use device-pixel coordinates and convolve 1D footprints in binary64. The
13-tap reduction is an equal mix of two separable kernels. Only intermediate
pyramid texels round toward zero to half, and each draw stores RGBA8.
See rune/LICENSE and upstream cpu_boot/backdrop.rs and backdrop_blur.wgsl.
"""

from math import ceil, floor, frexp, fsum, ldexp, trunc

from .image_cases import _coverage, _linear, _srgb, _store, _unit
from .scenes import ZERO, _paint, _scene

WIDTHS = (1.58, 4.53, 9.62, 19.51, 39.15, 78.36, 156.2)
INNER = ((-1, 0.5), (1, 0.5))
OUTER = ((-2, 0.25), (0, 0.5), (2, 0.25))
TENT = ((-1, 0.25), (0, 0.5), (1, 0.25))
POINT = ((0, 1),)


def _half(v):
    power = max(-24, frexp(v)[1] - 11)
    return ldexp(trunc(ldexp(v, -power)), power)


def _read(pixel):
    r, g, b, a = pixel
    return _linear(r / 255), _linear(g / 255), _linear(b / 255), a / 255


def _axis(center, kernel, limits, pitch, size):
    """Distribute each tap over the centers on either side, merging edge hits."""
    low, high = limits
    weights = {}
    for offset, mass in kernel:
        place = min(high, max(low, center + offset * pitch))
        coordinate = max(0, min(size - 1, place / pitch - 0.5))
        i = floor(coordinate)
        share = mass * (coordinate - i)
        weights[i] = weights.get(i, 0) + mass - share
        if share:
            weights[i + 1] = weights.get(i + 1, 0) + share
    return weights.items()


def _sample(grid, xs, ys):
    values = [(a * b, grid[x, y]) for x, a in xs for y, b in ys]
    return tuple(fsum(w * c[k] for w, c in values) for k in range(4))


def _filter(grid, shape, pitch, region, centers, kernel):
    axes = [
        [_axis(p, kernel, limits, pitch, n) for p in line]
        for line, limits, n in zip(centers, region, shape, strict=True)
    ]
    return (_sample(grid, xs, ys) for ys in axes[1] for xs in axes[0])


def _mix(a, b, amount):
    return tuple((1 - amount) * x + amount * y for x, y in zip(a, b, strict=True))


def _pyramid(frame, size, item, device):
    sigma = item["params"][0]
    width = min(WIDTHS[-1], max(sigma, WIDTHS[0]))
    last = next(i for i in range(1, len(WIDTHS)) if WIDTHS[i] >= width)
    a, b = WIDTHS[last - 1 : last + 1]
    share = (width**2 - a**2) / (b**2 - a**2)
    reach = 3 * min(sigma, WIDTHS[-1]) + 2
    x, y, w, h = item["rect"]
    region = [
        (max(0, p - reach), min(n, p + length + reach))
        for p, length, n in ((x, w, size[0]), (y, h, size[1]))
    ]
    step = 2 ** (last + 1)
    origin = [floor(low / step) * step for low, _ in region]
    local = [
        (low - base, high - base)
        for (low, high), base in zip(region, origin, strict=True)
    ]
    extent = [128 * ceil(high / 128) for _, high in local]

    def level(i):
        pitch = 2 ** (i + 1)
        shape = [n // pitch for n in extent]
        spans = [
            range(max(0, floor(lo / pitch) - 2), min(n, ceil(hi / pitch) + 2))
            for (lo, hi), n in zip(local, shape, strict=True)
        ]
        keys = [(i, j) for j in spans[1] for i in spans[0]]
        centers = [[(t + 0.5) * pitch for t in line] for line in spans]
        return pitch, shape, keys, centers

    def store(keys, fine, coarse, weight):
        return {
            key: tuple(map(_half, _mix(f, c, weight)))
            for key, f, c in zip(keys, fine, coarse, strict=True)
        }

    source = {p: _read(pixel) for p, pixel in frame.items()}
    bounds = (
        [(floor(lo) + 0.5, ceil(hi) - 0.5) for lo, hi in region] if device else region
    )
    down = []
    for m in range(last + 1):
        pitch, shape, keys, centers = level(m)
        if m == 0:
            centers = [
                [p + start for p in line]
                for line, start in zip(centers, origin, strict=True)
            ]
        inputs = source, size, pitch / 2, bounds, centers
        source = store(keys, _filter(*inputs, INNER), _filter(*inputs, OUTER), 0.5)
        down.append(source)
        bounds, size = local, shape
    for m in reversed(range(last)):
        pitch, shape, keys, centers = level(m)
        coarse = _filter(source, size, pitch * 2, local, centers, TENT)
        fine = _filter(down[m], shape, pitch, local, centers, POINT)
        source = store(keys, fine, coarse, share if m + 1 == last else 1)
        size = shape

    def sample(x, y):
        xs, ys = [
            _axis(p - start, POINT, (0, n), 2, n // 2)
            for p, start, n in zip((x, y), origin, extent, strict=True)
        ]
        return _sample(source, xs, ys)

    return sample


def _matrix(col, matrix):
    *rgb, a = col
    straight = [*(_srgb(v / a) for v in rgb), a] if a > 1e-6 else ZERO
    vector = (*straight, 1)
    *rgb, alpha = [
        _unit(fsum(v * matrix[i + j] for j, v in enumerate(vector)))
        for i in range(0, 20, 5)
    ]
    return *(_linear(v) * alpha for v in rgb), alpha


def _render(scene, device):
    size = scene["width"], scene["height"]
    frame = {
        (x, y): _store(scene["clear"]) for y in range(size[1]) for x in range(size[0])
    }
    for item in scene["primitives"]:
        backdrop = item["params"][1] == 13
        if backdrop:
            sample = _pyramid(frame, size, item, device)
        for (i, j), pixel in frame.items():
            x, y = i + 0.5, j + 0.5
            amount = _coverage(item, x, y)
            if not amount:
                continue
            color = item["fill"]
            if backdrop:
                amount *= color[3]
                if "clip_radii" in item:
                    l, t, r, b = item["clip"]
                    mask = {
                        "rect": (l, t, r - l, b - t),
                        "radii": item["clip_radii"],
                        "clip": (0, 0, *size),
                    }
                    amount *= _coverage(mask, x, y)
                color = sample(x, y)
                if "matrix" in item:
                    color = _matrix(color, item["matrix"])
            dest = _read(pixel)
            keep = 1 - amount * (1 if backdrop else color[3])
            frame[i, j] = _store(
                v * amount + d * keep for v, d in zip(color, dest, strict=True)
            )
    return b"".join(frame.values())


def _panel(sigma, rect=(0, 0, 16, 12), *, opacity=1, matrix=None, **fields):
    item = _paint(
        13,
        rect,
        params=(sigma, int(matrix is not None), 1),
        fill=(0, 0, 0, opacity),
        border=ZERO,
        clip=fields.pop("clip", (0, 0, 64, 64)),
        **fields,
    )
    if matrix is not None:
        item["matrix"] = list(matrix)
    return item


def _box(rect, fill):
    return _paint(0, rect, fill=fill, clip=(0, 0, 64, 64), border=ZERO)


def cases(device=False):
    red = _box((1, 2, 5, 6), (1, 0, 0, 1))
    cyan = _box((8, 9, 8, 3), (0, 1, 1, 1))
    gold = _box((4, 6, 5, 5), (0.75, 0.25, 0, 0.75))
    base = red, cyan
    dark = (0, 0, 0, 1)
    swap = (0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1, 0)
    contrast = (
        (1.25, 0, 0, 0, -0.125)
        + (0.25, 0.5, 0.25, 0, 0)
        + (0, 0, -1, 0, 1)
        + (0.125, 0, 0, 0.5, 0.1875)
    )
    frames = {}

    def add(name, *records, size=(16, 12), clear=dark):
        scene = _scene(*records, size=size, clear=clear)
        frames["backdrop-" + name] = scene, _render(scene, device)

    add("impulse", _box((1, 0, 1, 1), (0, 1, 0, 1)), _panel(0.25))
    add("fractional", *base, _panel(2.875))
    add("rounded", *base, _panel(4.25, (1.25, 0.75, 13, 10.25), radii=(2, 4, 3, 1)))
    add("clip", *base, _panel(5.5, clip=(2, 1, 14, 11), clip_radii=(2, 3, 4, 1)))
    add("opacity", *base, _panel(8.25, opacity=0.6875))
    add("transparent", red, gold, _panel(3, opacity=0.8125), clear=ZERO)
    add("order", red, _panel(2), cyan)
    add("twice", red, _panel(2), cyan, _panel(6, (3, 1, 10, 6)))
    add(
        "offset",
        _box((10, 0, 2, 16), (1, 0, 0, 1)),
        _panel(2, (18, 2, 6, 10)),
        size=(32, 16),
    )
    add(
        "column",
        _box((0, 4, 1, 3), (1, 1, 1, 1)),
        _panel(8, (0, 0, 1, 16)),
        size=(1, 16),
    )
    add("swap", *base, _panel(1.25, matrix=swap))
    add("contrast", gold, red, _panel(3.5, matrix=contrast), clear=ZERO)
    add("bias", _panel(3, (0, 0, 3, 4), matrix=contrast), size=(3, 4), clear=ZERO)
    for sigma in (12, 30):
        add(f"wide-{sigma}", *base, _panel(sigma))
    # Keep the two deepest levels distinct even after RGBA8 quantization.
    stripe = _box((8, 0, 8, 3), (1, 0, 0, 1))
    for sigma in (70, 180):
        add(f"wide-{sigma}", stripe, _panel(sigma, (0, 0, 64, 3)), size=(64, 3))
    return frames
