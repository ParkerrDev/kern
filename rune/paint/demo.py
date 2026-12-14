"""Build the site's three views of Kern's mark from a single triangulation."""

import argparse
import json

from forms.solid import extrude
from rune.paint.scenes import ZERO, _paint, _scene
from rune.paint.srgb import decode

SIZE = (720, 256)
VIEW = (0, 0, *SIZE)
# The two paths in docs/mark.svg in its original 40-unit coordinate system.
POLYGONS = (
    ((7, 7), (14, 7), (14, 33), (7, 33)),
    ((17, 17), (26, 7), (35, 7), (23, 20), (35, 33), (26, 33), (17, 23)),
)


def color(hex_rgb):
    return *(decode(c) for c in bytes.fromhex(hex_rgb)), 1.0


def paint(kind, rect, *, clip=VIEW, **fields):
    return _paint(kind, rect, clip=clip, border=ZERO, **fields)


def bounds(points, margin=0):
    x, y = zip(*points)
    return (
        min(x) - margin,
        min(y) - margin,
        max(x) - min(x) + 2 * margin,
        max(y) - min(y) + 2 * margin,
    )


def wire(a, b, outer):
    radius = 1.5 if outer else 0.875
    return paint(
        5,
        bounds([a, b], radius),
        radii=(*a, *b),
        fill=color("c4fb74" if outer else "5e7452"),
        params=(radius, 1, 1),
    )


def contour(stage, points, x_origin):
    mesh = extrude(points, 1)

    def at(i):
        x, y, _ = mesh.vertices[i]
        return x_origin + 4 * x, 48 + 4 * y

    edges = {}
    for face in mesh.faces:
        if any(mesh.vertices[i][2] == 0 for i in face):
            continue
        mask = 0
        for k, (a, b) in enumerate(zip(face, face[1:] + face[:1])):
            edge = tuple(sorted((a, b)))
            edges[edge] = edges.get(edge, 0) + 1
            if abs(a - b) in (1, len(mesh.profile) - 1):
                mask += 1 << k
        if stage == 2:
            a, b, c = map(at, face)
            yield paint(
                6,
                bounds([a, b, c]),
                radii=(*a, *b),
                uv=(*c, 0, 0),
                params=(mask, 0, 1),
                fill=color("10130e"),
            )
    if stage < 2:
        for (a, b), uses in sorted(edges.items(), key=lambda pair: -pair[1]):
            if stage or uses == 1:
                yield wire(at(a), at(b), uses == 1)
        if stage:
            for i in range(len(mesh.profile)):
                x, y = at(i)
                yield paint(
                    0, (x - 3.5, y - 3.5, 7, 7), radii=(3.5,) * 4, fill=color("e8ffcd")
                )


def projection(column):
    # Keep each transform centered on its icon in device pixels.
    cx, cy = 120 + 240 * column, 128
    box = (cx - 80, cy - 80, 160, 160)
    if column == 0:
        return paint(8, box, params=(0, 0, 0), fill=(0, 0, 0, 1), turn=(-0.375, cx, cy))
    if column == 1:
        return _paint(
            8,
            box,
            clip=VIEW,
            params=(0, 0, 3),
            fill=(0, 0, 0, 1),
            border=(1, -0.3125, 0, 1),
            uv=(0.3125 * cy, 0, 0, 0),
        )
    g, h = 1 / 448, -1 / 1024
    i = 1 - g * cx - h * cy
    a, b, c, d = 0.85, -0.1, 0.1, 0.88
    matrix = (a + cx * g, b + cx * h, c + cy * g, d + cy * h)
    shift = (cx * i - a * cx - b * cy, cy * i - c * cx - d * cy, 0, 0)
    return _paint(
        8, box, clip=VIEW, params=(0, 0, 5), fill=(g, h, i, 1), border=matrix, uv=shift
    )


def _marks(*, transformed=False, blurred=False, finished=False):
    ink = []
    end = paint(9, ZERO, fill=ZERO, params=(0, 0, 0))
    for column in range(3):
        x = 40 + 240 * column
        stage = 2 if transformed or blurred or finished else column
        if transformed:
            ink.append(projection(column))
        rect = (x, 48, 160, 160)
        if blurred:
            ink.append(
                paint(8, rect, fill=(0, 0, 0, 1), params=(0, (0, 2, 9)[column], 0))
            )
        if stage < 2:
            ink.append(
                _paint(
                    0,
                    rect,
                    radii=(36,) * 4,
                    fill=ZERO,
                    border=color("42533c"),
                    params=(2, 0, 1),
                    clip=VIEW,
                )
            )
        else:
            ink.append(
                paint(
                    1,
                    (x, 57, 160, 160),
                    radii=(36,) * 4,
                    fill=(0, 0, 0, 0.75),
                    params=(0, 9, 1),
                )
            )
            ink.append(
                paint(
                    8,
                    ZERO,
                    fill=(0, 0, 0, 1),
                    params=(0, 0, 0),
                    clip_radii=(36,) * 4,
                    clip=(x, 48, x + 160, 208),
                )
            )
            ink.append(paint(4, rect, fill=color("ddffa8"), uv=color("ade758")))
        for points in POLYGONS:
            ink.extend(contour(stage, points, x))
        if stage == 2:
            ink.append(end)
        if transformed or blurred:
            ink.append(end)
    return ink


def scene(transformed=False, *, blurred=False):
    ink = _marks(transformed=transformed, blurred=blurred)
    return _scene(*ink, size=SIZE, clear=color("111610"))


def backdrop():
    """Cover the lower half of each finished mark with a frosted pane."""
    ink = _marks(finished=True)
    for column, sigma in enumerate((1.58, 4.53, 9.62)):
        pane = (24 + 240 * column, 128, 192, 96)
        corners = (24,) * 4
        ink.append(
            paint(13, pane, radii=corners, fill=(0, 0, 0, 1), params=(sigma, 0, 1))
        )
        ink.append(
            _paint(
                4,
                pane,
                radii=corners,
                clip=VIEW,
                fill=ZERO,
                border=(0.5,) * 4,
                uv=(0.0625,) * 4,
                params=(1, 0, 1),
            )
        )
    return _scene(*ink, size=SIZE, clear=color("111610"))


def images():
    """Magnify and tile one 16 by 16 RGBA sprite."""
    pixels = []
    for y in range(16):
        for x in range(16):
            stem = 3 <= x < 6
            arm = 7 <= x and 0 <= x - 6 - abs(2 * y - 15) // 2 < 3
            if 3 <= y < 13 and (stem or arm):
                pixels.extend((16, 19, 14, 255))
            else:
                pixels.extend((221 - 3 * y, 255 - 2 * y, 168 - 5 * y, 255))
    ink = []
    for i, (flags, mode) in enumerate(((4, 0), (0, 1), (4, 4))):
        x = 40 + 240 * i
        ink.append(
            paint(
                1,
                (x, 57, 160, 160),
                radii=(36,) * 4,
                fill=(0, 0, 0, 0.75),
                params=(0, 9, 1),
            )
        )
        ink.append(
            _paint(
                7,
                (x, 48, 160, 160),
                radii=(36,) * 4,
                clip=VIEW,
                uv=(0, 0, 16, 16),
                border=(x, 48, 80, 80),
                params=(0, flags, mode),
                fill=(0, 0, 0, 1),
            )
        )
    frame = _scene(*ink, size=SIZE, clear=color("111610"))
    frame["images"] = {"width": 16, "height": 16, "data": pixels}
    return frame


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    style = cli.add_mutually_exclusive_group()
    style.add_argument("--transforms", action="store_true")
    style.add_argument("--blur", action="store_true")
    style.add_argument("--images", action="store_true")
    style.add_argument("--backdrop", action="store_true")
    args = cli.parse_args()
    if args.images:
        frame = images()
    elif args.backdrop:
        frame = backdrop()
    else:
        frame = scene(args.transforms, blurred=args.blur)
    print(json.dumps(frame, indent=2))
