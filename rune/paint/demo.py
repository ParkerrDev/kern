"""Build the site's three views of Kern's mark from a single triangulation."""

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


def contour(stage, points):
    mesh = extrude(points, 1)

    def at(i):
        x, y, _ = mesh.vertices[i]
        return 40 + 240 * stage + 4 * x, 48 + 4 * y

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


def scene():
    ink = []
    for stage in range(3):
        x = 40 + 240 * stage
        rect = (x, 48, 160, 160)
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
            ink.extend(contour(stage, points))
        if stage == 2:
            ink.append(paint(9, ZERO, fill=ZERO, params=(0, 0, 0)))
    return _scene(*ink, size=SIZE, clear=color("111610"))


if __name__ == "__main__":
    print(json.dumps(scene(), indent=2))
